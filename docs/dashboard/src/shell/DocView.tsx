import { useMemo } from "react";
import { Marked } from "marked";
import { findDoc, docSets } from "./docs";
import { agents } from "./nav";

function slugify(text: string) {
  return text
    .toLowerCase()
    .replace(/<[^>]+>/g, "")
    .replace(/[^\p{L}\p{N}\s-]/gu, "")
    .trim()
    .replace(/\s+/g, "-");
}

function rewriteHref(href: string, setKey: string): { href: string; external: boolean } {
  if (/^(https?:|mailto:)/.test(href)) return { href, external: true };
  if (href.startsWith("#")) return { href: `#/docs/${setKey}/__SELF__${href}`, external: false };
  const m = /^(?:\.\/)?(?:docs\/)?([0-9]{2}-[a-z0-9-]+)\.md(#.*)?$/i.exec(href);
  if (m) return { href: `#/docs/${setKey}/${m[1]}${m[2] ?? ""}`, external: false };
  if (/^(?:\.\/)?README\.md$/i.test(href) || href === "../README.md") return { href: `#/docs/${setKey}/readme`, external: false };
  return { href, external: false };
}

export function DocView({ setKey, slug }: { setKey: string; slug: string }) {
  const { set, doc } = findDoc(setKey, slug);
  const html = useMemo(() => {
    if (!set || !doc) return "";
    const seen = new Map<string, number>();
    const marked = new Marked({ gfm: true });
    marked.use({
      // Only "~~text~~" is strikethrough. The plans use "~" for "approximately" (e.g. "~7M (~$140M)").
      tokenizer: {
        del(src: string) {
          const m = /^~~(?=[^\s~])([\s\S]*?[^\s~])~~(?!~)/.exec(src);
          if (!m) return undefined;
          return { type: "del", raw: m[0], text: m[1], tokens: this.lexer.inlineTokens(m[1]) };
        },
      },
      renderer: {
        heading({ tokens, depth }) {
          const inner = this.parser.parseInline(tokens);
          let id = slugify(inner);
          const n = seen.get(id) ?? 0;
          seen.set(id, n + 1);
          if (n) id = `${id}-${n}`;
          const mark = depth > 1 ? `<a class="md-anchor" href="#${id}" aria-hidden="true" tabindex="-1">#</a>` : "";
          return `<h${depth} id="${id}">${mark}${inner}</h${depth}>\n`;
        },
        link({ href, title, tokens }) {
          const text = this.parser.parseInline(tokens);
          const r = rewriteHref(href, set.key);
          const h = r.href.replace("__SELF__", doc.slug);
          return `<a href="${h}"${title ? ` title="${title}"` : ""}${r.external ? ' target="_blank" rel="noopener noreferrer"' : ""}>${text}</a>`;
        },
        table(token) {
          const head = token.header.map((c) => `<th${c.align ? ` style="text-align:${c.align}"` : ""}>${this.parser.parseInline(c.tokens)}</th>`).join("");
          const rows = token.rows
            .map((r) => `<tr>${r.map((c) => `<td${c.align ? ` style="text-align:${c.align}"` : ""}>${this.parser.parseInline(c.tokens)}</td>`).join("")}</tr>`)
            .join("");
          return `<div class="md-table"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`;
        },
      },
    });
    return marked.parse(doc.text) as string;
  }, [set, doc]);

  if (!set || !doc) return <p className="p-8 text-muted-foreground">That document is not in the dashboard.</p>;
  const meta = agents[set.key];
  const i = set.docs.indexOf(doc);
  const prev = set.docs[i - 1];
  const next = set.docs[i + 1];
  return (
    <div className="mx-auto max-w-4xl px-5 py-10 md:px-10">
      <div className="mb-6 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        <span className={`inline-block size-2 rounded-full ${meta.dot}`} />
        <span className="font-mono tracking-[0.14em] uppercase">{set.name}</span>
        <span>·</span>
        <span className="font-mono">{set.agent}</span>
        <span>·</span>
        <span className="font-mono break-all">docs/moon/{set.folder}/{doc.file}</span>
      </div>
      <article className="md" dangerouslySetInnerHTML={{ __html: html }} />
      <nav className="mt-12 grid gap-3 border-t border-border pt-6 sm:grid-cols-2">
        {prev ? (
          <a href={`#/docs/${set.key}/${prev.slug}`} className="rounded-xl border border-border bg-card p-4 hover:bg-muted">
            <span className="block font-mono text-[11px] tracking-[0.14em] text-muted-foreground uppercase">Previous</span>
            <span className="mt-1 block font-medium">{prev.title}</span>
          </a>
        ) : <span />}
        {next ? (
          <a href={`#/docs/${set.key}/${next.slug}`} className="rounded-xl border border-border bg-card p-4 text-right hover:bg-muted">
            <span className="block font-mono text-[11px] tracking-[0.14em] text-muted-foreground uppercase">Next</span>
            <span className="mt-1 block font-medium">{next.title}</span>
          </a>
        ) : <span />}
      </nav>
    </div>
  );
}

export const allDocCount = docSets.reduce((n, s) => n + s.docs.length, 0);
