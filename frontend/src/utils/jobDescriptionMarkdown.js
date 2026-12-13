const sectionLabels = [
  'Company Description', 'Job Description', 'Job Summary',
  'Roles and Responsibilities', 'Roles & Responsibilities', 'Key Responsibilities',
  'Responsibilities', 'Requirements', 'Preferred Qualifications', 'Qualifications',
  'Technical Skills', 'Benefits',
].join('|')

// Keep formatting out of code, URLs, link destinations, and literal paths.
const inlineLiteral = /(?<!\x60)(\x60+)(?!\x60).*?\1(?!\x60)|!?\[[^\]\n]*\]\([^)\n]*\)|<[^>\n]+>|(?:https?:\/\/|\b[a-z]:\\|\\\\)[^\s<>]+/gi
const sectionMarker = new RegExp(
  '(?<!\\S)(?:(?<wrap>\\*{1,2}|_{1,2})(?<emphasized>' + sectionLabels + ')(?<inner>:?)\\k<wrap>(?<outer>:?)' +
  '|(?:\\*{2}|__|#{1,6}[ \\t]+)?(?<plain>' + sectionLabels + ')(?<colon>:|(?=[ \\t]*$)))(?=[ \\t]|$)',
  'gi',
)
const listMarker = /(?<!\S)(?:(?<bullet>[•▪◦*+-])|(?<number>\d{1,3})(?<suffix>[.)]))[ \t]+(?=\S)/g
const bulletGlyph = /^[•▪◦]$/

function mapProseLines(source, transform) {
  let fence = ''
  return source.split('\n').map((line) => {
    const marker = /^ {0,3}(\x60{3,}|~{3,})(.*)$/.exec(line)
    if (fence) {
      if (marker?.[1][0] === fence[0] && marker[1].length >= fence.length && !marker[2].trim()) fence = ''
      return line
    }
    if (marker) {
      fence = marker[1]
      return line
    }
    return /^(?: {4}|\t)/.test(line) ? line : transform(line)
  }).join('\n')
}

function decodeEscapedBreaks(line) {
  const decode = (text) => text.replace(/(\\+)(?:r\\n|n)/g, (match, slashes) =>
    slashes.length === 1 ? '\n' : match)
  let start = 0
  let output = ''
  for (const literal of line.matchAll(inlineLiteral)) {
    output += decode(line.slice(start, literal.index)) + literal[0]
    start = literal.index + literal[0].length
  }
  return output + decode(line.slice(start))
}

function maskLiterals(line) {
  // Offsets still refer to the original line, including case and punctuation.
  return line.replace(inlineLiteral, (literal) => 'x'.repeat(literal.length))
}

function recoverList(line, inline, inSection = false) {
  const [first, ...rest] = maskLiterals(line).matchAll(listMarker)
  if (!first) return line

  const prefix = line.slice(0, first.index)
  const { bullet, number, suffix } = first.groups
  const explicitBullet = bulletGlyph.test(bullet)
  const laterGlyphs = explicitBullet ? rest.filter((marker) => bulletGlyph.test(marker.groups.bullet)) : []
  const startsList = !prefix.trim() || /[.!?;:][ \t]*$/.test(prefix)
  if (!startsList && !(inSection && laterGlyphs.length)) return line

  const items = [first]
  if (explicitBullet) {
    items.push(...laterGlyphs)
  } else if (inline && number) {
    let next = Number(number) + 1
    // A series of consecutive markers supplies evidence for a flattened list.
    for (const marker of rest) {
      if (marker.groups.suffix !== suffix || Number(marker.groups.number) !== next) continue
      items.push(marker)
      next += 1
    }
  } else if (inline && bullet) {
    for (const marker of rest) {
      if (marker.groups.bullet !== bullet) continue
      const content = line.slice(marker.index + marker[0].length)
      if (/^(?:\p{Lu}|\.NET\b)/u.test(content) || /[.!?;:][ \t]*$/.test(line.slice(0, marker.index))) {
        items.push(marker)
      }
    }
  }
  if (items.length === 1 && !explicitBullet) return line

  const rendered = items.map((marker, index) => {
    const item = line.slice(marker.index, items[index + 1]?.index ?? line.length)
    return explicitBullet ? '- ' + item.slice(marker[0].length) : item
  }).join('\n')
  return prefix.trim() ? prefix.trimEnd() + '\n\n' + rendered : prefix + rendered
}

function recoverSections(line, flat) {
  if (/^ {0,3}#{1,6}[ \t]/.test(line)) return line
  const candidates = Array.from(maskLiterals(line).matchAll(sectionMarker))
  const startsWithSection = candidates.length > 0 && !line.slice(0, candidates[0].index).trim()
  const sections = candidates.filter(({ index, groups }) => {
    const before = line.slice(0, index)
    // In a run of labels with no sentence punctuation, lowercase "requirements:"
    // may still be part of a sentence, such as "document system requirements:".
    const distinctLabel = groups.wrap || (groups.colon && /^\p{Lu}/u.test(groups.plain))
    return !before.trim() || /[.!?;][ \t]*$/.test(before) ||
      (startsWithSection && distinctLabel)
  })
  if (!sections.length) return recoverList(line, flat)

  let offset = 0
  const blocks = []
  for (const section of sections) {
    const { index, groups } = section
    const text = line.slice(offset, index).trim()
    if (text) blocks.push(recoverList(text, true, offset > 0))
    const label = groups.emphasized || groups.plain
    const colon = groups.inner || groups.outer || groups.colon || ''
    blocks.push('# ' + label + colon)
    offset = index + section[0].length
  }
  const tail = line.slice(offset).trimStart()
  if (tail) blocks.push(recoverList(tail, true, true))
  return '\n\n' + blocks.join('\n\n')
}

export function prepareJobDescription(description) {
  const source = description.replace(/\r\n?/g, '\n')
  const decoded = mapProseLines(source, decodeEscapedBreaks)
  const flat = !decoded.trim().includes('\n')
  return mapProseLines(decoded, (line) => recoverSections(line, flat))
}

export function preserveJobSoftBreaks() {
  return function addBreaks(node) {
    if (!node.children) return
    node.children = node.children.flatMap((child) => {
      if (child.type === 'text' && child.value.includes('\n')) {
        return child.value.split('\n').flatMap((value, index) => {
          const text = { type: 'text', value }
          return index ? [{ type: 'break' }, text] : [text]
        })
      }
      addBreaks(child)
      return child
    })
  }
}
