// Add a reference to the brief: an image (copied into the project's references folder by the engine), a note or a
// link, each with the creator's own note about it. An image stays on this Mac: no prompt ever carries it, only the
// note can be part of one.
import fs from "node:fs";
import path from "node:path";
import { connection, NextResponse } from "next/server";
import { PROJECTS_ROOT } from "@/lib/config";
import { engineRefusal, failure } from "@/lib/assisted";
import { runMb } from "@/lib/mb";

const IMAGES = new Set([".png", ".jpg", ".jpeg", ".webp"]);
const MAX_BYTES = 25 << 20;

export async function POST(req: Request) {
  await connection();
  const form = await req.formData();
  const project = String(form.get("project_id") || "");
  if (!/^[0-9A-Za-z]{4,40}$/.test(project)) return failure(400, "BAD_REQUEST", "bad project id");
  const about = String(form.get("about") || "").trim().slice(0, 600);
  const note = String(form.get("note") || "").trim().slice(0, 2000);
  const link = String(form.get("link") || "").trim().slice(0, 600);
  const upload = form.get("file");
  const extra = about ? ["--about", about] : [];
  const staging = path.join(PROJECTS_ROOT, "_uploads", `ref-${Date.now()}`);
  try {
    if (upload && typeof upload !== "string" && upload.size > 0) {
      const ext = path.extname(upload.name).toLowerCase();
      if (!IMAGES.has(ext)) return failure(400, "BAD_REQUEST", `a reference image is png, jpg or webp (got ${ext || "no type"})`);
      if (upload.size > MAX_BYTES) return failure(400, "BAD_REQUEST", "that image is larger than 25 MB");
      fs.mkdirSync(staging, { recursive: true });
      const file = path.join(staging, `reference${ext}`);
      fs.writeFileSync(file, Buffer.from(await upload.arrayBuffer()));
      const r = await runMb(["brief", "ref", "add", "-p", project, "--file", file, ...extra]);
      return r.ok ? NextResponse.json(r) : engineRefusal(r);
    }
    if (!note && !link) return failure(400, "BAD_REQUEST", "give an image, a note or a link");
    const r = await runMb(["brief", "ref", "add", "-p", project, ...(link ? ["--link", link] : ["--note", note]), ...extra]);
    return r.ok ? NextResponse.json(r) : engineRefusal(r);
  } finally {
    fs.rmSync(staging, { recursive: true, force: true }); // the engine keeps its own copy in the project folder
  }
}
