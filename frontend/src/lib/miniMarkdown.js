function inline(text) {
  const parts = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\s][^*]*\*|_[^_\s][^_]*_|\[[^\]]+\]\([^)]*\))/g;
  let last = 0;
  let match = pattern.exec(text);
  while (match) {
    if (match.index > last) parts.push({ type: "text", text: text.slice(last, match.index) });
    const token = match[0];
    if (token.startsWith("**")) parts.push({ type: "strong", text: token.slice(2, -2) });
    else if (token.startsWith("`")) parts.push({ type: "code", text: token.slice(1, -1) });
    else if (token.startsWith("[")) parts.push({ type: "text", text: token.slice(1, token.indexOf("]")) });
    else parts.push({ type: "em", text: token.slice(1, -1) });
    last = match.index + token.length;
    match = pattern.exec(text);
  }
  if (last < text.length) parts.push({ type: "text", text: text.slice(last) });
  return parts;
}

export function parseMarkdown(source) {
  const blocks = [];
  let list = null;
  let paragraph = [];

  const closeParagraph = () => {
    if (paragraph.length) {
      blocks.push({ type: "p", children: inline(paragraph.join(" ")) });
      paragraph = [];
    }
  };
  const closeList = () => {
    list = null;
  };

  for (const raw of String(source || "").replace(/\r\n?/g, "\n").split("\n")) {
    const line = raw.trimEnd();
    if (!line.trim()) {
      closeParagraph();
      closeList();
      continue;
    }
    const bullet = line.match(/^\s*([-*•])\s+(.*)$/);
    const numbered = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
    const heading = line.match(/^\s*#{1,6}\s+(.*)$/);
    if (bullet || numbered) {
      closeParagraph();
      const ordered = Boolean(numbered);
      if (!list || list.ordered !== ordered) {
        list = { type: "list", ordered, items: [] };
        blocks.push(list);
      }
      list.items.push(inline((bullet || numbered)[2]));
    } else if (heading) {
      closeParagraph();
      closeList();
      blocks.push({ type: "p", children: [{ type: "strong", text: heading[1].replace(/\*\*/g, "") }] });
    } else {
      closeList();
      paragraph.push(line.trim());
    }
  }
  closeParagraph();
  return blocks;
}
