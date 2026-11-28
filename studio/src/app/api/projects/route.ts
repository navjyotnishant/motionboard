import { connection, NextResponse } from "next/server";
import { productions } from "@/lib/data";
import { DbError } from "@/lib/db";

// The Production Dashboard's list. Every field is computed from engine rows at read time (lib/production.ts).
export async function GET() {
  await connection();
  try {
    return NextResponse.json(productions());
  } catch (e) {
    if (e instanceof DbError) return NextResponse.json({ error: e.code, message: e.message }, { status: 503 });
    throw e;
  }
}
