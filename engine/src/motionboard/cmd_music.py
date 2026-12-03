"""mb music: compose a song or instrumental bed with the optional local ACE-Step 1.5 model."""

import time
from pathlib import Path

import typer

from motionboard.cli import JsonOpt, app, run
from motionboard.jobs import queue, worker
from motionboard.music import acestep
from motionboard.report import MbError


@app.command()
def music(
    prompt: str = typer.Option(..., "--prompt", help="Producer's brief: genre, mood, instruments, feel"),
    seconds: float = typer.Option(30.0, "--seconds", help="Length, 10 to 600 seconds"),
    bpm: int = typer.Option(None, "--bpm", help="Tempo, 30 to 300"),
    key: str = typer.Option("", "--key", help='Key, e.g. "E Minor"'),
    lyrics_file: Path = typer.Option(None, "--lyrics-file", help="Lyrics with section tags; none for instrumental"),
    takes: int = typer.Option(1, "--takes", help="How many takes, 1 to 4"),
    seed: int = typer.Option(None, "--seed", help="Fix the seed to repeat a take"),
    out: Path = typer.Option(None, "--out", help="Output .wav (default: ./music-<time>.wav)"),
    keep_server: bool = typer.Option(False, "--keep-server", help="Leave the ACE-Step server running afterwards"),
    as_json: bool = JsonOpt,
) -> None:
    """Make music locally with ACE-Step 1.5 (optional model, free, MIT). Nothing is paid or uploaded."""

    def go(conn, r):
        if not acestep.installed():
            raise MbError("MISSING_TOOL", f"ACE-Step 1.5 is not installed at {acestep.install_dir()}",
                          hint="Run ./install.sh and say yes to the music model, or: "
                          + " && ".join(acestep.install_commands()),
                          data={"install": acestep.install_commands(),
                                "disk_gb": acestep.INSTALL_GB + acestep.WEIGHTS_GB})
        if worker.running_pid() is not None and queue.jobs(conn):
            raise MbError("BUSY", "A clip render is running. ACE-Step is not covered by the memory guard, "
                          "so it never runs during a render.",
                          hint="mb queue --pause, wait for the shot, then try again")
        lyrics = lyrics_file.read_text() if lyrics_file else ""
        req = acestep.Request(prompt=prompt, seconds=seconds, bpm=bpm, key=key, lyrics=lyrics, takes=takes, seed=seed)
        try:
            req.body()
        except ValueError as e:
            raise MbError("INVALID_INPUT", str(e)) from e
        dst = (out or Path.cwd() / f"music-{time.strftime('%Y%m%d-%H%M%S')}.wav").expanduser().resolve()
        first_run = not acestep.weights_present()
        started = False
        if not acestep.server_up():
            acestep.start_server()
            started = True
            r.verified.append("started the ACE-Step API server (MLX backend) on 127.0.0.1")
        try:
            t0 = time.time()
            saved = acestep.generate(req, dst)
        finally:
            if started and not keep_server:
                acestep.stop_server()
                r.verified.append("stopped the ACE-Step server, so it holds no memory")
        r.data = {"takes": saved, "seconds": seconds, "instrumental": not lyrics, "took_s": round(time.time() - t0),
                  "first_run_download_gb": acestep.WEIGHTS_GB if first_run else 0}
        r.verified.append(f"saved {len(saved)} take(s): " + ", ".join(Path(s["path"]).name for s in saved))
        r.not_verified.append("nobody has listened to the take yet; play it before using it")
        if lyrics:
            r.not_verified.append("sung words may differ from the lyrics; check them by ear")
        r.next = f"mb project new --title \"<title>\" --song {saved[0]['path']}"

    run("mb music", as_json, go)
