import MathText from '../components/ui/MathText'
import '../styles/math.css'

const testCases = [
  {
    title: '01 — Plain text preservation',
    text: 'This is ordinary academic text. Delta Star remains Delta Star.',
    expected: 'No mathematical transformation.',
  },
  {
    title: '02 — Inline mathematics',
    text: String.raw`The function $\delta^*$ processes words over $\Sigma^*$.`,
    expected: 'Two inline mathematical expressions.',
  },
  {
    title: '03 — Display mathematics',
    text: String.raw`$$\delta^*(q,wa)=\delta(\delta^*(q,w),a)$$`,
    expected: 'One centred mathematical expression.',
  },
  {
    title: '04 — Hebrew and inline mathematics',
    text: String.raw`הפונקציה $\delta^*$ מקבלת מצב $q$ ומילה $w$.`,
    expected: 'Hebrew RTL with isolated LTR mathematics.',
  },
  {
    title: '05 — Hebrew and display mathematics',
    text: String.raw`הגדרת בסיס:

$$\delta^*(q,\varepsilon)=q$$

כאשר המילה ריקה, המצב אינו משתנה.`,
    expected: 'Hebrew paragraphs surrounding a formula.',
  },
  {
    title: '06 — Machine learning',
    text: String.raw`$$\theta_{t+1}=\theta_t-\eta\nabla J(\theta_t)$$`,
    expected: 'Gradient descent notation.',
  },
  {
    title: '07 — Probability',
    text: String.raw`$$P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}$$`,
    expected: 'A correctly formatted fraction.',
  },
  {
    title: '08 — Linear algebra',
    text: String.raw`$$A=\begin{pmatrix}1&2\\3&4\end{pmatrix}$$`,
    expected: 'A two-by-two matrix.',
  },
  {
    title: '09 — Alternative delimiters',
    text: String.raw`Inline: \(x^2+y^2\)

Display:

\[\int_0^1 x^2\,dx=\frac{1}{3}\]`,
    expected: 'Both LaTeX delimiter styles rendered.',
  },
  {
    title: '10 — Invalid mathematical command',
    text: String.raw`Invalid expression: $\notARealCommand{x}$`,
    expected: 'Original expression displayed as fallback.',
  },
  {
    title: '11 — Unclosed delimiter',
    text: 'An incomplete expression: $x^2',
    expected: 'Original text preserved.',
  },
  {
    title: '12 — Untrusted mathematical command',
    text: String.raw`$\href{javascript:alert(1)}{Click}$`,
    expected: 'No executable link or JavaScript execution.',
  },
  {
    title: '13 — Multiple expressions',
    text: String.raw`Given $x=2$ and $y=3$, we obtain $x+y=5$.`,
    expected: 'Three independent inline expressions.',
  },
  {
    title: '14 — Empty input',
    text: '',
    expected: 'No error and no rendered content.',
  },
]

export default function MathLab() {
  return (
    <div style={{ maxWidth: 1000, margin: '0 auto' }}>
      <header style={{ marginBottom: 28 }}>
        <p style={{ color: '#6579b7', fontSize: 12 }}>
          DEVELOPMENT LABORATORY
        </p>

        <h1 style={{ fontSize: 32, fontWeight: 700 }}>
          Mathematical rendering tests
        </h1>

        <p style={{ color: '#64748b', marginTop: 8 }}>
          Synthetic test cases. No AI requests or lecture data.
        </p>
      </header>

      {testCases.map((test) => (
        <section
          key={test.title}
          style={{
            background: 'white',
            border: '1px solid #e2e8f0',
            borderRadius: 12,
            padding: 24,
            marginBottom: 16,
          }}
        >
          <h2 style={{ fontWeight: 600 }}>
            {test.title}
          </h2>

          <p style={{
            fontSize: 12,
            color: '#64748b',
            margin: '12px 0 4px',
          }}>
            RAW INPUT
          </p>

          <pre style={{
            whiteSpace: 'pre-wrap',
            overflowWrap: 'anywhere',
            background: '#f1f5f9',
            padding: 12,
            borderRadius: 6,
            fontSize: 13,
          }}>
            {test.text || '(empty string)'}
          </pre>

          <p style={{
            fontSize: 12,
            color: '#64748b',
            margin: '16px 0 4px',
          }}>
            RENDERED OUTPUT
          </p>

          <div style={{
            padding: 16,
            border: '1px solid #e2e8f0',
            borderRadius: 6,
            minHeight: 50,
          }}>
            <MathText text={test.text} />
          </div>

          <p style={{
            fontSize: 13,
            color: '#64748b',
            marginTop: 12,
          }}>
            Expected: {test.expected}
          </p>
        </section>
      ))}
    </div>
  )
}
