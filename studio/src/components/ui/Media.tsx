"use client";
// Images and videos from a project's folder. When the file is no longer on disk (the folder was deleted or moved),
// the media route answers 404 and these show "File missing" in the same box instead of a broken image.
import { useEffect, useRef, useState } from "react";

const MISSING = "File missing";

function Missing({ className, style }: { className?: string; style?: React.CSSProperties }) {
  return (
    <div data-media-missing role="img" aria-label={MISSING} title="This file is no longer in the project folder"
      className={`flex items-center justify-center bg-s2 p-1 text-center text-[11px] text-fg3 ${className ?? ""}`} style={style}>
      {MISSING}
    </div>
  );
}

export function MediaImage({ src, alt = "", className, style, loading }: {
  src: string; alt?: string; className?: string; style?: React.CSSProperties; loading?: "lazy" | "eager";
}) {
  const [gone, setGone] = useState(false);
  const ref = useRef<HTMLImageElement>(null);
  // An image can fail before React attaches its handler; a finished image with no size failed.
  useEffect(() => { setGone(false); const i = ref.current; if (i?.complete && i.naturalWidth === 0) setGone(true); }, [src]);
  if (gone) return <Missing className={className} style={style} />;
  // eslint-disable-next-line @next/next/no-img-element
  return <img ref={ref} src={src} alt={alt} loading={loading} className={className} style={style} onError={() => setGone(true)} />;
}

export function MediaVideo({ ref, className, src, ...rest }: React.ComponentProps<"video"> & { src: string }) {
  const [gone, setGone] = useState(false);
  useEffect(() => { setGone(false); }, [src]);
  if (gone) return <Missing className={className} />;
  return <video ref={ref} src={src} className={className} {...rest} onError={() => setGone(true)} />;
}
