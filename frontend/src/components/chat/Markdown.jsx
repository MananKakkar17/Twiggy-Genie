import { parseMarkdown } from "../../lib/miniMarkdown.js";

function Inline({ parts }) {
  return parts.map((part, i) => {
    if (part.type === "strong") return <strong key={i}>{part.text}</strong>;
    if (part.type === "em") return <em key={i}>{part.text}</em>;
    if (part.type === "code") return <code key={i}>{part.text}</code>;
    return part.text;
  });
}

export default function Markdown({ text }) {
  const blocks = parseMarkdown(text);
  return (
    <div className="md">
      {blocks.map((block, i) => {
        if (block.type === "list") {
          const Tag = block.ordered ? "ol" : "ul";
          return (
            <Tag key={i} className={block.ordered ? "md-ol" : "md-ul"}>
              {block.items.map((item, j) => (
                <li key={j}>
                  <Inline parts={item} />
                </li>
              ))}
            </Tag>
          );
        }
        return (
          <p key={i}>
            <Inline parts={block.children} />
          </p>
        );
      })}
    </div>
  );
}
