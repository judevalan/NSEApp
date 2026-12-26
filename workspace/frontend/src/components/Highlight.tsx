// Highlights the first case-insensitive occurrence of `query` inside `text`.
// Matching is rendered, not just implied, so a user can see why a row matched.
export function Highlight({ text, query }: { text: string; query?: string }) {
  const q = query?.trim();
  if (!q) return <>{text}</>;

  const index = text.toLowerCase().indexOf(q.toLowerCase());
  if (index === -1) return <>{text}</>;

  const before = text.slice(0, index);
  const match = text.slice(index, index + q.length);
  const after = text.slice(index + q.length);

  return (
    <>
      {before}
      <mark className="bg-brand-100 text-brand-700 rounded-[3px] px-0.5 font-semibold">{match}</mark>
      {after}
    </>
  );
}
