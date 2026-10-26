import { render } from '@testing-library/react'
import { expect, it } from 'vitest'
import { HighlightText } from './HighlightText'

it('highlights Chinese and case-insensitive English without interpreting HTML or regex', () => {
  const { container, rerender } = render(<HighlightText text="雪山上的机器人 ROBOT" query="雪山 robot" />)
  expect([...container.querySelectorAll('mark')].map(x => x.textContent)).toEqual(['雪山', 'ROBOT'])
  rerender(<HighlightText text="<script>+ [a]" query="[a]" />)
  expect(container.querySelector('script')).toBeNull()
  expect(container.querySelector('mark')?.textContent).toBe('[a]')
})
