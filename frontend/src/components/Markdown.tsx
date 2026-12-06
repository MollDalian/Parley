import { isValidElement, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import type { Components } from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'
import remarkGfm from 'remark-gfm'
import { CheckIcon, CopyIcon } from './icons'

function languageOf(children: ReactNode): string {
  const element: unknown = Array.isArray(children) ? children[0] : children
  if (!isValidElement<{ className?: string }>(element)) return ''
  const match = /language-([\w+-]+)/.exec(element.props.className ?? '')
  return match ? match[1] : ''
}

/** Code block with language label and copy button; replaces the default <pre>. */
function CodeBlock({ children }: { children?: ReactNode }) {
  const ref = useRef<HTMLPreElement>(null)
  const [copied, setCopied] = useState(false)
  const label = languageOf(children)

  async function copy() {
    const text = ref.current?.innerText ?? ''
    try {
      await navigator.clipboard.writeText(text)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard refused */
    }
  }

  return (
    <div className="code-block">
      <div className="code-block__bar">
        <span className="code-block__lang">{label || 'code'}</span>
        <button type="button" className="code-block__copy" onClick={() => void copy()}>
          {copied ? <CheckIcon size={13} /> : <CopyIcon size={13} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre ref={ref}>{children}</pre>
    </div>
  )
}

function ExternalLink({ href = '', children }: { href?: string; children?: ReactNode }) {
  const isExternal = /^https?:\/\//i.test(href)
  return (
    <a href={href} {...(isExternal ? { target: '_blank', rel: 'noreferrer noopener' } : {})}>
      {children}
    </a>
  )
}

function TableWrapper({ children }: { children?: ReactNode }) {
  return (
    <div className="table-wrap">
      <table>{children}</table>
    </div>
  )
}

const components: Components = {
  pre: CodeBlock,
  a: ExternalLink,
  table: TableWrapper,
}

export function Markdown({ content }: { content: string }) {
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        rehypePlugins={[[rehypeHighlight, { ignoreMissing: true, detect: false }]]}
        components={components}
      >
        {content}
      </ReactMarkdown>
    </div>
  )
}
