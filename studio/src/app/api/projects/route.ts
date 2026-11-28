import { connection, NextResponse } from "next/server";
import { listProjects } from "@/lib/data";
import { DbError } from "@/lib/db";

export async function GET() {
  await connection();
  try {
    return NextResponse.json({ projects: listProjects() });
  } catch (e) {
    if (e instanceof DbError) return NextResponse.json({ error: e.code, message: e.message }, { status: 503 });
    throw e;
  }
}
