import type { ReactNode } from "react";
import { parseInline, parseMarkdown, type Block, type Inline } from "../markdown";

function renderInline(nodes: Inline[]): ReactNode[] {
  return nodes.map((node, index) => {
    switch (node.t) {
      case "text":
        return node.text;
      case "code":
        return <code key={index}>{node.text}</code>;
      case "strong":
        return <strong key={index}>{renderInline(node.children)}</strong>;
      case "em":
        return <em key={index}>{renderInline(node.children)}</em>;
      case "link":
        return node.href.startsWith("#/") ? (
          <a key={index} href={node.href}>
            {renderInline(node.children)}
          </a>
        ) : (
          <a key={index} href={node.href} target="_blank" rel="noreferrer noopener">
            {renderInline(node.children)}
          </a>
        );
    }
  });
}

const inline = (text: string) => renderInline(parseInline(text));

function renderBlock(block: Block, index: number, renderAsk: (id: string) => ReactNode): ReactNode {
  switch (block.t) {
    case "h": {
      const Tag = `h${Math.min(6, block.level + 1)}` as "h2";
      return <Tag key={index}>{inline(block.text)}</Tag>;
    }
    case "p":
      return <p key={index}>{inline(block.text)}</p>;
    case "ul":
      return (
        <ul key={index}>
          {block.items.map((item, i) => (
            <li key={i}>{inline(item)}</li>
          ))}
        </ul>
      );
    case "ol":
      return (
        <ol key={index}>
          {block.items.map((item, i) => (
            <li key={i}>{inline(item)}</li>
          ))}
        </ol>
      );
    case "code":
      return (
        <pre key={index} className="md-code">
          <code>{block.text}</code>
        </pre>
      );
    case "quote":
      return <blockquote key={index}>{inline(block.text)}</blockquote>;
    case "hr":
      return <hr key={index} />;
    case "table":
      return (
        <div key={index} className="md-table-wrap">
          <table className="md-table">
            <thead>
              <tr>
                {block.head.map((cell, i) => (
                  <th key={i}>{inline(cell)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row, r) => (
                <tr key={r}>
                  {row.map((cell, c) => (
                    <td key={c}>{inline(cell)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    case "ask":
      return <div key={index}>{block.ids.map((id) => renderAsk(id))}</div>;
  }
}

/** Renders a markdown note. `renderAsk` draws the answer widget for an inline question id. */
export function MarkdownView({ source, renderAsk }: { source: string; renderAsk: (id: string) => ReactNode }) {
  return <div className="md">{parseMarkdown(source).map((block, i) => renderBlock(block, i, renderAsk))}</div>;
}
