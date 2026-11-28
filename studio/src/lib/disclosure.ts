// What the consent panel promises, taken from the engine so the panel, the API, the command line and the chat
// skills say the same thing. "Never sent" holds only the engine's guarantees (media is never read into a prompt);
// path filtering and the limits of what can be detected are reported apart from it, never as part of "never".
export type Sends = { content: string; sent: boolean; note?: string }[];
export type Disclosure = { filtered: string; caution: string };
export type Disclosed = { never: string[]; filtered: string; caution: string };

export function disclose(sends: Sends, disclosure: Partial<Disclosure> | undefined): Disclosed {
  if (!disclosure?.filtered || !disclosure?.caution) throw new Error("the engine did not report what it filters");
  return { never: sends.filter((s) => s.note === "never").map((s) => s.content), filtered: disclosure.filtered,
    caution: disclosure.caution };
}
