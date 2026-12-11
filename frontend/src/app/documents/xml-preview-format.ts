export interface XmlToken {
  readonly text: string;
  readonly tone: 'text' | 'tag' | 'attribute' | 'value' | 'comment' | 'entity';
}

const XML_PARTS =
  /<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<\?[\s\S]*?\?>|<!DOCTYPE(?:\s[^<]*?\]>|[^>]*>)|<\/?(?:[^<>"']|"[^"]*"|'[^']*')*>|[^<]+|</g;
const TAG_START = /^<\/?([^\s/>]+)/;
const ATTRIBUTES = /([^\s=<>/]+)(\s*=\s*)("[^"]*"|'[^']*')/g;
const ENTITIES = /(&#(?:x[0-9a-f]+|[0-9]+);|&[^\s;<&]+;)/gi;

export function decodeXml(bytes: ArrayBuffer): string {
  const head = new Uint8Array(bytes, 0, Math.min(256, bytes.byteLength));
  if ((head[0] === 0xff && head[1] === 0xfe) || (head[0] === 0x3c && head[1] === 0)) {
    return new TextDecoder('utf-16le').decode(bytes);
  }
  if ((head[0] === 0xfe && head[1] === 0xff) || (head[0] === 0 && head[1] === 0x3c)) {
    return new TextDecoder('utf-16be').decode(bytes);
  }
  const declaration = new TextDecoder()
    .decode(head)
    .match(/^\s*<\?xml\s+[^?]*?\bencoding\s*=\s*["']([\w.-]+)["']/i);
  try {
    return new TextDecoder(declaration?.[1] ?? 'utf-8').decode(bytes);
  } catch {
    return new TextDecoder().decode(bytes);
  }
}

export function previewXml(source: string): XmlToken[] {
  const parts = source.match(XML_PARTS) ?? [];
  // Les DTD et le texte mixte restent affichés tels quels ; rien n'est interprété.
  const formatted = /<!DOCTYPE|\bxml:space\s*=\s*["']preserve["']/.test(source)
    ? parts
    : (indentXml(parts) ?? parts);
  return formatted.flatMap(highlight);
}

function indentXml(parts: string[]): string[] | null {
  const stack: { name: string; text: boolean; children: boolean }[] = [];
  const result: string[] = [];

  function line(part: string): void {
    if (result.length) result.push('\n', '  '.repeat(Math.min(stack.length, 40)));
    result.push(part);
  }

  for (const [index, part] of parts.entries()) {
    const parent = stack.at(-1);
    const tag = part.match(TAG_START)?.[1];
    if (part.startsWith('</')) {
      const current = stack.pop();
      if (!current || current.name !== tag || (current.text && current.children)) return null;
      if (current.children) line(part);
      else result.push(part);
    } else if (part.startsWith('<![CDATA[') || !part.startsWith('<')) {
      if (part.trim() || (parts[index + 1]?.startsWith('</') && parent && !parent.children)) {
        if (!parent) return null;
        parent.text = true;
        result.push(part);
      }
    } else {
      if (part === '<') return null;
      if (parent) parent.children = true;
      line(part);
      if (tag && !part.startsWith('<!') && !part.startsWith('<?') && !part.endsWith('/>')) {
        stack.push({ name: tag, text: false, children: false });
      }
    }
  }
  return stack.length ? null : result;
}

function highlight(part: string): XmlToken[] {
  if (part.startsWith('<!')) return [{ text: part, tone: 'comment' }];
  const start = part.match(TAG_START)?.[0];
  if (!start) {
    return part
      .split(ENTITIES)
      .filter(Boolean)
      .map((text) => ({
        text,
        tone: text.startsWith('&') && text.endsWith(';') ? 'entity' : 'text',
      }));
  }

  const tokens: XmlToken[] = [{ text: start, tone: 'tag' }];
  const tail = part.slice(start.length);
  let end = 0;
  for (const match of tail.matchAll(ATTRIBUTES)) {
    tokens.push(
      { text: tail.slice(end, match.index), tone: 'tag' },
      { text: match[1], tone: 'attribute' },
      { text: match[2], tone: 'tag' },
      { text: match[3], tone: 'value' },
    );
    end = match.index + match[0].length;
  }
  tokens.push({ text: tail.slice(end), tone: 'tag' });
  return tokens;
}
