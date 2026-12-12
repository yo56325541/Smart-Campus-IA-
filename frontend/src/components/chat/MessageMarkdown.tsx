import { Fragment, type ReactNode } from "react";

/**
 * Rendu Markdown minimal des réponses de l'assistant, sans dépendance et sans HTML injecté :
 * titres (#), listes (-, •, 1.), citations (>), **gras**, *italique*, `code` et liens http(s).
 */
const INLINE = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*|https?:\/\/[^\s)<>]+)/g;

function renderInline(text: string, keyPrefix: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={key}>{renderInline(part.slice(2, -2), key)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={key} className="rounded bg-navy-100/70 px-1 py-0.5 font-mono text-[0.85em]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (/^https?:\/\//.test(part)) {
      const url = part.replace(/[.,;:]+$/, "");
      const trailing = part.slice(url.length);
      return (
        <Fragment key={key}>
          <a href={url} target="_blank" rel="noopener noreferrer" className="break-all text-turquoise-700 underline">
            {url}
          </a>
          {trailing}
        </Fragment>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }
    return <Fragment key={key}>{part}</Fragment>;
  });
}

type Block =
  | { kind: "heading" | "paragraph" | "quote" | "rule"; lines: string[] }
  | { kind: "list"; ordered: boolean; items: string[] };

function toBlocks(source: string): Block[] {
  const blocks: Block[] = [];
  for (const raw of source.replace(/\r\n/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    const last = blocks[blocks.length - 1];
    const bullet = line.match(/^\s*(?:[-*•])\s+(.*)$/);
    const ordered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (!line.trim()) {
      blocks.push({ kind: "paragraph", lines: [] });
    } else if (/^\s*-{3,}\s*$/.test(line)) {
      blocks.push({ kind: "rule", lines: [line] });
    } else if (/^#{1,6}\s+/.test(line)) {
      blocks.push({ kind: "heading", lines: [line.replace(/^#{1,6}\s+/, "")] });
    } else if (line.startsWith(">")) {
      const text = line.replace(/^>\s?/, "");
      if (last?.kind === "quote") last.lines.push(text);
      else blocks.push({ kind: "quote", lines: [text] });
    } else if (bullet || ordered) {
      const item = (bullet ?? ordered)![1];
      if (last?.kind === "list" && last.ordered === Boolean(ordered)) last.items.push(item);
      else blocks.push({ kind: "list", ordered: Boolean(ordered), items: [item] });
    } else if (last?.kind === "paragraph" && last.lines.length) {
      last.lines.push(line);
    } else {
      blocks.push({ kind: "paragraph", lines: [line] });
    }
  }
  return blocks.filter((b) => (b.kind === "list" ? b.items.length : b.lines.length));
}

export default function MessageMarkdown({ content }: { content: string }) {
  return (
    <div className="space-y-2">
      {toBlocks(content).map((block, i) => {
        const key = `b${i}`;
        if (block.kind === "rule") {
          return <hr key={key} className="border-navy-200" />;
        }
        if (block.kind === "heading") {
          return (
            <p key={key} className="font-bold text-navy-900">
              {renderInline(block.lines[0], key)}
            </p>
          );
        }
        if (block.kind === "quote") {
          return (
            <blockquote key={key} className="border-l-2 border-turquoise-500 pl-3 text-[0.95em] text-navy-700">
              {block.lines.map((l, j) => (
                <p key={`${key}-${j}`}>{renderInline(l, `${key}-${j}`)}</p>
              ))}
            </blockquote>
          );
        }
        if (block.kind === "list") {
          const List = block.ordered ? "ol" : "ul";
          return (
            <List key={key} className={`space-y-1 pl-5 ${block.ordered ? "list-decimal" : "list-disc"}`}>
              {block.items.map((item, j) => (
                <li key={`${key}-${j}`}>{renderInline(item, `${key}-${j}`)}</li>
              ))}
            </List>
          );
        }
        return (
          <p key={key}>
            {block.lines.map((l, j) => (
              <Fragment key={`${key}-${j}`}>
                {j > 0 && <br />}
                {renderInline(l, `${key}-${j}`)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
