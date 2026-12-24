import { describe, expect, it } from "vitest";
import { parseMarkdown } from "./miniMarkdown.js";

describe("parseMarkdown", () => {
  it("handles bold in a sentence", () => {
    expect(parseMarkdown("Reply **yes** to place it.")).toEqual([
      {
        type: "p",
        children: [
          { type: "text", text: "Reply " },
          { type: "strong", text: "yes" },
          { type: "text", text: " to place it." },
        ],
      },
    ]);
  });

  it("builds lists and starts a new one when the kind changes", () => {
    const blocks = parseMarkdown("- one\n- two\n1. first\n2. second");
    expect(blocks.map((b) => [b.type, b.ordered, b.items.length])).toEqual([
      ["list", false, 2],
      ["list", true, 2],
    ]);
  });

  it("never produces html or links from hostile text", () => {
    const blocks = parseMarkdown("<img src=x onerror=alert(1)> [click](javascript:alert(1))");
    const text = JSON.stringify(blocks);
    expect(text).toContain("<img src=x onerror=alert(1)>");
    expect(text).not.toContain("javascript:alert");
    expect(blocks[0].children.every((c) => ["text", "strong", "em", "code"].includes(c.type))).toBe(true);
  });

  it("turns headings into bold paragraphs and copes with empty input", () => {
    expect(parseMarkdown("## Menu")[0].children[0]).toEqual({ type: "strong", text: "Menu" });
    expect(parseMarkdown("")).toEqual([]);
    expect(parseMarkdown(null)).toEqual([]);
  });

  it("keeps a rupee amount that sits next to an asterisk list marker", () => {
    expect(parseMarkdown("* 2 × Dosa: ₹686")[0].items[0][0].text).toBe("2 × Dosa: ₹686");
  });
});
