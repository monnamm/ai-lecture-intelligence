import { Fragment, lazy, Suspense } from 'react'
import ErrorBoundary from './ErrorBoundary'

const MathExpression = lazy(
  () => import('./MathExpression'),
)

interface Props {
  text: string
  className?: string
}

type TextPart = {
  type: 'text' | 'inline' | 'display'
  content: string
  original: string
}

function splitMathText(text: string): TextPart[] {
  const pattern =
    /(?<!\\)(\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$(?!\$)([^\n$]+?)\$)/g

  const parts: TextPart[] = []
  let lastIndex = 0

  for (const match of text.matchAll(pattern)) {
    const index = match.index ?? 0

    if (index > lastIndex) {
      const plain = text.slice(lastIndex, index)

      parts.push({
        type: 'text',
        content: plain,
        original: plain,
      })
    }

    const display = match[2] !== undefined ||
      match[3] !== undefined

    parts.push({
      type: display ? 'display' : 'inline',
      content:
        match[2] ??
        match[3] ??
        match[4] ??
        match[5] ??
        '',
      original: match[0],
    })

    lastIndex = index + match[0].length
  }

  if (lastIndex < text.length) {
    const plain = text.slice(lastIndex)

    parts.push({
      type: 'text',
      content: plain,
      original: plain,
    })
  }

  return parts
}

export default function MathText({
  text,
  className = '',
}: Props) {
  const parts = splitMathText(text)

  return (
    <span className={`math-text ${className}`} dir="auto">
      {parts.map((part, index) => (
        <Fragment key={index}>
          {part.type === 'text'
            ? part.content
            : (
                <ErrorBoundary
                  key={`${part.type}:${part.original}`}
                  fallback={
                    <span
                      className="math-fallback math-unavailable"
                      dir="ltr"
                      title="Mathematical renderer unavailable"
                    >
                      {part.original}
                    </span>
                  }
                >
                  <Suspense
                    fallback={
                      <span
                        className="math-loading"
                        dir="ltr"
                        aria-busy="true"
                      >
                        {part.original}
                      </span>
                    }
                  >
                    <MathExpression
                      part={{
                        type: part.type,
                        content: part.content,
                        original: part.original,
                      }}
                    />
                  </Suspense>
                </ErrorBoundary>
              )}
        </Fragment>
      ))}
    </span>
  )
}
