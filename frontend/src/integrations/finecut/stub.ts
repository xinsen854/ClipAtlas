export const fineCutUiAvailable = false

export function mountFineCut(
  root: HTMLElement,
  _options: { planId: string; onDirtyChange?: (dirty: boolean) => void },
): () => void {
  root.replaceChildren()
  return () => root.replaceChildren()
}
