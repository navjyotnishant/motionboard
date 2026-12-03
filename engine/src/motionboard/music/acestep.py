"""ACE-Step 1.5 client: start its macOS API server when needed, ask for music, save the files.

ACE-Step is an optional, separately installed open music model (MIT licence). It is not part of
Motionboard. This module only talks to its documented REST API on 127.0.0.1:
POST /release_task, POST /query_result, GET /v1/audio, GET /health.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from motionboard import config

REPO_URL = "https://github.com/ACE-Step/ACE-Step-1.5.git"
DEFAULT_PORT = 8001
INSTALL_GB = 1.2   # Python packages (uv sync)
WEIGHTS_GB = 16.0  # checkpoints fetched on the first run (DiT turbo, two 5 Hz LMs, text encoder, VAE)


def install_dir() -> Path:
    return Path(os.environ.get("MB_ACESTEP_DIR", Path.home() / "ACE-Step-1.5")).expanduser()


def base_url() -> str:
    return os.environ.get("MB_ACESTEP_URL", f"http://127.0.0.1:{DEFAULT_PORT}")


def installed() -> bool:
    d = install_dir()
    return (d / "start_api_server_macos.sh").exists() and (d / ".venv").exists()


def weights_present() -> bool:
    return (install_dir() / "checkpoints" / "acestep-v15-turbo").is_dir()


def install_commands() -> list[str]:
    d = install_dir()
    return [f"git clone --depth 1 {REPO_URL} {d}", f"cd {d} && uv sync"]


# ---------- server ----------

def _get(url: str, timeout: float = 5.0) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def _post(path: str, data: dict, timeout: float = 600.0) -> dict:
    req = urllib.request.Request(base_url() + path, data=json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def server_up() -> bool:
    try:
        return _get(base_url() + "/health").get("data", {}).get("status") == "ok"
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _pid_file() -> Path:
    return config.home() / "acestep.pid"


def _log_file() -> Path:
    d = config.home() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d / "acestep.log"


def start_server(timeout: float = 120.0) -> int:
    """Start ACE-Step's macOS API server (MLX backend) in its own process group. Returns its pid."""
    d = install_dir()
    env = dict(os.environ, CHECK_UPDATE="false")
    with open(_log_file(), "ab") as log:  # the child keeps its own copy of the handle
        proc = subprocess.Popen(["bash", str(d / "start_api_server_macos.sh")], cwd=d, stdout=log, stderr=log,
                                stdin=subprocess.DEVNULL, env=env, start_new_session=True)
    _pid_file().write_text(str(proc.pid))
    end = time.time() + timeout
    while time.time() < end:
        if server_up():
            return proc.pid
        if proc.poll() is not None:
            raise RuntimeError(f"ACE-Step server exited early; see {_log_file()}")
        time.sleep(2)
    raise TimeoutError(f"ACE-Step server did not answer within {timeout:.0f} s; see {_log_file()}")


def stop_server() -> bool:
    """Stop a server this module started (the whole process group). Returns True if one was stopped."""
    p = _pid_file()
    if not p.exists():
        return False
    try:
        pid = int(p.read_text().strip())
        os.killpg(os.getpgid(pid), signal.SIGTERM)
        stopped = True
    except (ValueError, ProcessLookupError, PermissionError):
        stopped = False
    p.unlink(missing_ok=True)
    return stopped


# ---------- generation ----------

@dataclass
class Request:
    prompt: str
    seconds: float = 30.0
    bpm: int | None = None
    key: str = ""
    lyrics: str = ""          # empty means instrumental
    takes: int = 1
    seed: int | None = None
    fmt: str = "wav"

    def body(self) -> dict:
        if not self.prompt.strip():
            raise ValueError("prompt is empty")
        if not 10 <= self.seconds <= 600:
            raise ValueError("seconds must be between 10 and 600")
        if not 1 <= self.takes <= 4:
            raise ValueError("takes must be between 1 and 4")
        b = {"prompt": self.prompt.strip(), "lyrics": self.lyrics.strip() or "[Instrumental]",
             "audio_duration": float(self.seconds), "thinking": True, "batch_size": self.takes,
             "audio_format": self.fmt, "inference_steps": 8, "time_signature": "4"}
        if self.bpm:
            if not 30 <= self.bpm <= 300:
                raise ValueError("bpm must be between 30 and 300")
            b["bpm"] = int(self.bpm)
        if self.key:
            b["key_scale"] = self.key
        if self.seed is not None:
            b["use_random_seed"] = False
            b["seed"] = int(self.seed)
        return b


def generate(req: Request, out: Path, poll: float = 5.0, timeout: float = 1800.0) -> list[dict]:
    """Submit one task, wait for it, and save each take next to `out` (out.wav, out-2.wav, ...)."""
    task = _post("/release_task", req.body())
    tid = task["data"]["task_id"]
    end = time.time() + timeout
    while True:
        time.sleep(poll)
        row = _post("/query_result", {"task_id_list": [tid]})["data"][0]
        if row["status"] == 1:
            break
        if row["status"] == 2:
            raise RuntimeError(f"ACE-Step task failed: {str(row.get('result', ''))[:300]}")
        if time.time() > end:
            raise TimeoutError(f"ACE-Step task {tid} still running after {timeout:.0f} s")
    results = json.loads(row["result"]) if isinstance(row["result"], str) else row["result"]
    out.parent.mkdir(parents=True, exist_ok=True)
    saved = []
    for i, res in enumerate(results, start=1):
        dst = out if i == 1 else out.with_name(f"{out.stem}-{i}{out.suffix}")
        f = res["file"]
        url = base_url() + f if f.startswith("/") else f
        urllib.request.urlretrieve(url, dst)
        saved.append({"path": str(dst), "metas": res.get("metas", {}), "seed": res.get("seed_value")})
    return saved
