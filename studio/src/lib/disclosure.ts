// What the consent panel promises, taken from the engine (assist.disclosure()) so the panel, the API, the command
// line and the chat skills say the same thing. "Never sent" holds only the engine's guarantees (media is never read
// into a prompt); path filtering, its limits and what the creator must keep out are reported apart from it.
export type Sends = { content: string; sent: boolean; note?: string }[];
export type Disclosure = { never: string[]; filtered: string; limits: string; caution: string };

export function disclose(sends: Sends, disclosure: Partial<Disclosure> | undefined): Disclosure {
  const d = disclosure ?? {};
  if (!d.never || !d.filtered || !d.limits || !d.caution) throw new Error("the engine did not report its disclosure");
  const manifest = sends.filter((s) => s.note === "never").map((s) => s.content);
  if (JSON.stringify(manifest) !== JSON.stringify(d.never)) {
    throw new Error("the engine's manifest and disclosure disagree on what is never sent");
  }
  return { never: d.never, filtered: d.filtered, limits: d.limits, caution: d.caution };
}
