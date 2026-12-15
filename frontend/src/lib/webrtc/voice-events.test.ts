import { describe, expect, it } from "vitest";

import { parseVoiceEvent } from "@/lib/webrtc/voice-events";

describe("parseVoiceEvent", () => {
  it("parses a transcript and renames is_final", () => {
    const raw = '{"type":"transcript","text":"hello","is_final":true}';

    expect(parseVoiceEvent(raw)).toEqual({
      type: "transcript",
      text: "hello",
      isFinal: true,
    });
  });

  it("parses a state event", () => {
    expect(parseVoiceEvent('{"type":"state","state":"thinking"}')).toEqual({
      type: "state",
      state: "thinking",
    });
  });

  it("parses an interrupt event", () => {
    expect(parseVoiceEvent('{"type":"interrupt"}')).toEqual({
      type: "interrupt",
    });
  });

  it("parses a reply", () => {
    expect(parseVoiceEvent('{"type":"reply","text":"Hello"}')).toEqual({
      type: "reply",
      text: "Hello",
    });
  });

  it.each([
    ["a reply without text", '{"type":"reply"}'],
    ["binary data", new ArrayBuffer(4)],
    ["invalid JSON", "{not json"],
    ["JSON that is not an object", "42"],
    ["null", "null"],
    ["an unknown type", '{"type":"future-event"}'],
    ["a transcript without text", '{"type":"transcript","is_final":true}'],
    [
      "a transcript with a string flag",
      '{"type":"transcript","text":"hi","is_final":"yes"}',
    ],
    ["an unknown agent state", '{"type":"state","state":"dancing"}'],
  ])("rejects %s", (_name, raw) => {
    expect(parseVoiceEvent(raw)).toBeNull();
  });
});
