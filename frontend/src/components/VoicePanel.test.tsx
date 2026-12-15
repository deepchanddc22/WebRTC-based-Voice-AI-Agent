import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { VoicePanel } from "@/components/VoicePanel";
import { initialVoiceState, type VoiceState } from "@/store/models/voice";

function render(overrides: Partial<VoiceState> = {}) {
  return renderToStaticMarkup(
    <VoicePanel
      voice={{ ...initialVoiceState, ...overrides }}
      onStart={() => {}}
      onStop={() => {}}
    />,
  );
}

describe("VoicePanel", () => {
  it("offers to start when idle", () => {
    const html = render();

    expect(html).toContain("Start conversation");
    expect(html).toContain("Your conversation will appear here.");
    expect(html).not.toContain(`disabled=""`);
  });

  it("disables the button while connecting", () => {
    const html = render({ status: "connecting" });

    expect(html).toContain(`disabled=""`);
    expect(html).toContain("Connecting…");
  });

  it("shows the agent state and an end button when live", () => {
    const html = render({ status: "live", agentState: "thinking" });

    expect(html).toContain("End conversation");
    expect(html).toContain("Thinking");
    expect(html).toContain("Say something…");
  });

  it("announces errors and offers a retry", () => {
    const html = render({
      status: "error",
      error: "DEEPGRAM_API_KEY is not set",
    });

    expect(html).toContain('role="alert"');
    expect(html).toContain("DEEPGRAM_API_KEY is not set");
    expect(html).toContain("Try again");
  });

  it("lists final transcripts and shows the partial one separately", () => {
    const html = render({
      status: "live",
      transcripts: [
        { id: 1, role: "user", text: "first line" },
        { id: 2, role: "agent", text: "second line" },
      ],
      partialText: "still talking",
    });

    expect(html).toContain("first line");
    expect(html).toContain("second line");
    expect(html).toContain("You: ");
    expect(html).toContain("Agent: ");
    expect(html).toContain("still talking");
    expect(html).not.toContain("Say something…");
  });
});
