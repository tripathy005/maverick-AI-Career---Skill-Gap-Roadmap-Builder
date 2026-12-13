import Markdown from 'react-markdown'
import { prepareJobDescription, preserveJobSoftBreaks } from '../../utils/jobDescriptionMarkdown.js'
import { getSafeApplicationUrl } from '../../utils/jobUrlValidation.js'

const allowedElements = [
  'a', 'blockquote', 'br', 'code', 'em', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  'li', 'ol', 'p', 'pre', 'strong', 'ul',
]

function SafeLink({ href, children }) {
  if (!href) return <span>{children}</span>
  return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
}

function PreviewLink({ children }) {
  return <span>{children}</span>
}

const headings = { h1: 'h3', h2: 'h4', h3: 'h5', h4: 'h6', h5: 'h6', h6: 'h6' }
const detailsComponents = { ...headings, a: SafeLink }
const previewComponents = { ...headings, a: PreviewLink }
const remarkPlugins = [preserveJobSoftBreaks]

export default function JobDescription({ description, preview = false }) {
  const markdown = prepareJobDescription(description)
  return (
    <div className={`job-description ${preview ? 'job-description--preview' : 'job-description--full'}`}>
      <Markdown
        allowedElements={allowedElements}
        components={preview ? previewComponents : detailsComponents}
        remarkPlugins={remarkPlugins}
        skipHtml
        urlTransform={(url) => getSafeApplicationUrl(url) || undefined}
      >
        {markdown}
      </Markdown>
    </div>
  )
}
