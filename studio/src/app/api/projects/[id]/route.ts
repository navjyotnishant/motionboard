import { connection, NextResponse } from "next/server";
import { board } from "@/lib/data";

export async function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  await connection();
  const { id } = await ctx.params;
  const b = board(id);
  if (!b) return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 });
  return NextResponse.json(b);
}
