import { describe, expect, it } from "vitest";

import { makeStore } from "@/store";
import { initialVoiceState, MAX_TRANSCRIPTS } from "@/store/models/voice";

describe("voice model", () => {
  it("starts idle", () => {
    expect(makeStore().getState().voice).toEqual(initialVoiceState);
  });

  it("moves from connecting to live and clears the previous error", () => {
    const store = makeStore();

    store.dispatch.voice.failed("boom");
    store.dispatch.voice.connecting();
    expect(store.getState().voice).toMatchObject({
      status: "connecting",
      error: null,
    });

    store.dispatch.voice.connected();
    expect(store.getState().voice.status).toBe("live");
  });

  it("starting a new session clears the old conversation", () => {
    const store = makeStore();

    store.dispatch.voice.transcriptReceived({ text: "old", isFinal: true });
    store.dispatch.voice.connecting();

    expect(store.getState().voice.transcripts).toEqual([]);
  });

  it("keeps partial text separate from final transcripts", () => {
    const store = makeStore();

    store.dispatch.voice.transcriptReceived({ text: "hel", isFinal: false });
    expect(store.getState().voice).toMatchObject({
      partialText: "hel",
      transcripts: [],
    });

    store.dispatch.voice.transcriptReceived({ text: "hello", isFinal: true });
    expect(store.getState().voice).toMatchObject({
      partialText: "",
      transcripts: [{ id: 1, role: "user", text: "hello" }],
    });
  });

  it("gives every final transcript a unique id", () => {
    const store = makeStore();

    store.dispatch.voice.transcriptReceived({ text: "one", isFinal: true });
    store.dispatch.voice.transcriptReceived({ text: "two", isFinal: true });

    expect(store.getState().voice.transcripts.map((entry) => entry.id)).toEqual(
      [1, 2],
    );
  });

  it("keeps only the latest transcripts", () => {
    const store = makeStore();

    for (let index = 0; index < MAX_TRANSCRIPTS + 5; index += 1) {
      store.dispatch.voice.transcriptReceived({
        text: `line ${index}`,
        isFinal: true,
      });
    }

    const { transcripts } = store.getState().voice;
    expect(transcripts).toHaveLength(MAX_TRANSCRIPTS);
    expect(transcripts[0].text).toBe("line 5");
  });

  it("records agent state and drops it on failure and stop", () => {
    const store = makeStore();

    store.dispatch.voice.agentStateChanged("speaking");
    expect(store.getState().voice.agentState).toBe("speaking");

    store.dispatch.voice.failed("lost connection");
    expect(store.getState().voice).toMatchObject({
      status: "error",
      error: "lost connection",
      agentState: null,
    });

    store.dispatch.voice.agentStateChanged("listening");
    store.dispatch.voice.stopped();
    expect(store.getState().voice).toMatchObject({
      status: "idle",
      agentState: null,
    });
  });

  it("adds agent replies as agent entries and starts listening when connected", () => {
    const store = makeStore();
    store.dispatch.voice.connected();
    store.dispatch.voice.transcriptReceived({ text: "hi", isFinal: true });
    store.dispatch.voice.replyReceived("Hello, how can I help?");

    const { transcripts, agentState } = store.getState().voice;
    expect(agentState).toBe("listening");
    expect(transcripts.map((entry) => entry.role)).toEqual(["user", "agent"]);
    expect(transcripts[1].text).toBe("Hello, how can I help?");
  });
});
