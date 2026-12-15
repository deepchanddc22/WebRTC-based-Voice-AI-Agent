import { describe, expect, it } from "vitest";

import { makeStore } from "@/store";
import { initialVoiceState } from "@/store/models/voice";

describe("makeStore", () => {
  it("creates an independent store on every call", () => {
    const first = makeStore();
    const second = makeStore();

    first.dispatch.voice.connecting();

    expect(first.getState().voice.status).toBe("connecting");
    expect(second.getState().voice).toEqual(initialVoiceState);
  });
});
