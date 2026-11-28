"use client";
import { Suspense } from "react";
import { useParams } from "next/navigation";
import { BriefWorkspace } from "@/components/brief/BriefWorkspace";

function Inner() {
  const { id } = useParams<{ id: string }>();
  return <BriefWorkspace id={id} />;
}

export default function BriefPage() {
  return (
    <Suspense fallback={<div className="p-6 text-fg3">Loading…</div>}>
      <Inner />
    </Suspense>
  );
}
