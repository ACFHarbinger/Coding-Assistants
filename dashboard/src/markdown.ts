/** Small, safe markdown parser for owner notes. It builds data, never HTML. */

export type Block =
  | { t: "h"; level: number; text: string }
  | { t: "p"; text: string }
  | { t: "ul" | "ol"; items: string[] }
  | { t: "code"; lang: string; text: string }
  | { t: "quote"; text: string }
  | { t: "table"; head: string[]; rows: string[][] }
  | { t: "hr" }
  | { t: "ask"; ids: string[] };

export type Inline =
  | { t: "text"; text: string }
  | { t: "code"; text: string }
  | { t: "strong"; children: Inline[] }
  | { t: "em"; children: Inline[] }
  | { t: "link"; href: string; children: Inline[] };

const FENCE = /^```\s*([A-Za-z0-9_-]*)\s*$/;

function askIds(body: string): string[] {
  try {
    const parsed: unknown = JSON.parse(body);
    const rows = Array.isArray(parsed) ? parsed : [parsed];
    return rows
      .map((row) => (row && typeof row === "object" ? String((row as { id?: unknown }).id ?? "") : ""))
      .filter(Boolean);
  } catch {
    return [];
  }
}

function cells(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

const isRule = (line: string) => /^\s*([-*_])(\s*\1){2,}\s*$/.test(line);
const isTableSep = (line: string) => /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(line) && line.includes("-");

export function parseMarkdown(src: string): Block[] {
  const lines = src.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    const fence = FENCE.exec(line);
    if (fence) {
      const body: string[] = [];
      i++;
      while (i < lines.length && !/^```\s*$/.test(lines[i])) body.push(lines[i++]);
      i++;
      if (fence[1] === "ask") blocks.push({ t: "ask", ids: askIds(body.join("\n")) });
      else blocks.push({ t: "code", lang: fence[1], text: body.join("\n") });
      continue;
    }
    const heading = /^(#{1,6})\s+(.*?)\s*#*\s*$/.exec(line);
    if (heading) {
      blocks.push({ t: "h", level: heading[1].length, text: heading[2] });
      i++;
      continue;
    }
    if (isRule(line)) {
      blocks.push({ t: "hr" });
      i++;
      continue;
    }
    if (line.includes("|") && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      const head = cells(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim()) rows.push(cells(lines[i++]));
      blocks.push({ t: "table", head, rows });
      continue;
    }
    if (/^>\s?/.test(line)) {
      const quote: string[] = [];
      while (i < lines.length && /^>\s?/.test(lines[i])) quote.push(lines[i++].replace(/^>\s?/, ""));
      blocks.push({ t: "quote", text: quote.join(" ") });
      continue;
    }
    const bullet = /^\s*[-*+]\s+(.*)$/.exec(line);
    const numbered = /^\s*\d+[.)]\s+(.*)$/.exec(line);
    if (bullet || numbered) {
      const ordered = Boolean(numbered);
      const items: string[] = [];
      const pattern = ordered ? /^\s*\d+[.)]\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
      while (i < lines.length) {
        const match = pattern.exec(lines[i]);
        if (match) {
          items.push(match[1]);
          i++;
        } else if (/^\s{2,}\S/.test(lines[i]) && items.length) {
          items[items.length - 1] += " " + lines[i].trim();
          i++;
        } else break;
      }
      blocks.push({ t: ordered ? "ol" : "ul", items });
      continue;
    }
    const para: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !FENCE.test(lines[i]) &&
      !/^#{1,6}\s/.test(lines[i]) &&
      !/^>\s?/.test(lines[i]) &&
      !/^\s*([-*+]|\d+[.)])\s+/.test(lines[i]) &&
      !isRule(lines[i])
    )
      para.push(lines[i++].trim());
    blocks.push({ t: "p", text: para.join(" ") });
  }
  return blocks;
}

/** Only in-app routes and https links are links. Everything else stays plain text. */
export function safeHref(href: string): string | null {
  const text = href.trim();
  if (text.startsWith("#/")) return text;
  if (/^https:\/\/[^\s]+$/i.test(text)) return text;
  return null;
}

export function parseInline(text: string): Inline[] {
  const out: Inline[] = [];
  let rest = text;
  const push = (value: string) => {
    if (!value) return;
    const last = out[out.length - 1];
    if (last && last.t === "text") last.text += value;
    else out.push({ t: "text", text: value });
  };
  while (rest) {
    const code = /^`([^`]+)`/.exec(rest);
    if (code) {
      out.push({ t: "code", text: code[1] });
      rest = rest.slice(code[0].length);
      continue;
    }
    const strong = /^(\*\*|__)(?=\S)(.+?)(?<=\S)\1/.exec(rest);
    if (strong) {
      out.push({ t: "strong", children: parseInline(strong[2]) });
      rest = rest.slice(strong[0].length);
      continue;
    }
    const em = /^([*_])(?=\S)(.+?)(?<=\S)\1(?![A-Za-z0-9])/.exec(rest);
    if (em) {
      out.push({ t: "em", children: parseInline(em[2]) });
      rest = rest.slice(em[0].length);
      continue;
    }
    const link = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(rest);
    if (link) {
      const href = safeHref(link[2]);
      if (href) out.push({ t: "link", href, children: parseInline(link[1]) });
      else push(link[1]);
      rest = rest.slice(link[0].length);
      continue;
    }
    push(rest[0]);
    rest = rest.slice(1);
  }
  return out;
}
