import { describe, expect, it } from "vitest";
import { joinSpoken, lastAssistantText, plainSpeech, voiceProblem } from "./speech.js";

describe("speech helpers", () => {
  it("adds spoken words after what was already typed", () => {
    expect(joinSpoken("order a dosa", "and a lassi")).toBe("order a dosa and a lassi");
    expect(joinSpoken("", " haan ")).toBe("haan");
    expect(joinSpoken("hello", "")).toBe("hello");
  });

  it("turns a chat reply into something that reads well aloud", () => {
    const spoken = plainSpeech("Here's your order from **Chaat Hub 1**:\n- 2 × Dosa: ₹686\n**Total ₹1,200**");
    expect(spoken).toBe("Here's your order from Chaat Hub 1:. 2 × Dosa: 686 rupees. Total 1,200 rupees");
    expect(plainSpeech("Order #3ce14531 placed")).toBe("Order placed");
  });

  it("finds the text of the latest assistant turn", () => {
    const turns = [
      { role: "user", text: "hi" },
      { role: "assistant", blocks: [{ kind: "text", text: "one" }] },
      { role: "user", text: "yes" },
      { role: "assistant", blocks: [{ kind: "tool" }, { kind: "text", text: "Done" }, { kind: "text", text: "now" }] },
    ];
    expect(lastAssistantText(turns)).toBe("Done\nnow");
    expect(lastAssistantText([])).toBe("");
  });

  it("explains microphone problems in plain words", () => {
    expect(voiceProblem("not-allowed")).toMatch(/blocked/);
    expect(voiceProblem("no-speech")).toMatch(/did not hear/);
    expect(voiceProblem("weird")).toMatch(/type instead/);
  });
});
