import Link from "next/link";

// On a narrow window the actions wrap onto a second row instead of running off the screen. Each action keeps
// its own text on one line; the title truncates.
export function TopBar({ title, children }: { title?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <header className="flex min-h-12 shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line bg-s1 px-4 py-2">
      <Link href="/" className="flex shrink-0 items-center gap-2 text-fg hover:text-accent">
        <span className="inline-block h-3 w-3 rounded-sm bg-accent" />
        <span className="text-[13px] font-semibold tracking-wide">MOTIONBOARD</span>
      </Link>
      {title && <div className="min-w-0 flex-1 truncate text-[13px] text-fg2">{title}</div>}
      <div className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-2 [&>*]:whitespace-nowrap">
        {children}
        <Link href="/settings" className="rounded px-2 py-1 text-[12px] text-fg3 hover:bg-s3 hover:text-fg" title="Settings">Settings</Link>
      </div>
    </header>
  );
}
