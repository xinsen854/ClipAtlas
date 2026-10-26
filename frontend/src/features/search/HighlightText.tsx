/** Highlight literal query terms only; semantic similarity is explained separately. */
export function HighlightText({ text, query }: { text: string; query: string }) {
  const tokens = typeof Intl.Segmenter === 'function'
    ? [...new Intl.Segmenter('zh', { granularity: 'word' }).segment(query)].filter(x => x.isWordLike).map(x => x.segment)
    : query.split(/\s+/)
  const terms = [...new Set([query.trim(), ...tokens].filter(Boolean))].sort((a, b) => b.length - a.length)
  if (!terms.length) return <>{text}</>
  const escaped = terms.map(term => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const regex = new RegExp(`(${escaped.join('|')})`, 'giu')
  return <>{text.split(regex).map((part, i) => i % 2 ? <mark key={i}>{part}</mark> : part)}</>
}
