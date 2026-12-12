import katex from 'katex'
import 'katex/dist/katex.min.css'

interface MathExpressionPart {
  type: 'inline' | 'display'
  content: string
  original: string
}

function renderMathHtml(
  part: MathExpressionPart,
): string | null {
  try {
    return katex.renderToString(part.content, {
      displayMode: part.type === 'display',
      throwOnError: true,
      trust: false,
      strict: 'error',
      output: 'htmlAndMathml',
      maxExpand: 100,
      maxSize: 20,
    })
  } catch {
    return null
  }
}

export default function MathExpression({
  part,
}: {
  part: MathExpressionPart
}) {
  const html = renderMathHtml(part)

  if (html === null) {
    return (
      <span
        className="math-fallback"
        dir="ltr"
        title="Mathematical expression could not be rendered"
      >
        {part.original}
      </span>
    )
  }

  return (
    <span
      dir="ltr"
      className={
        part.type === 'display'
          ? 'math-display'
          : 'math-inline'
      }
      dangerouslySetInnerHTML={{ __html: html }}
    />
  )
}
