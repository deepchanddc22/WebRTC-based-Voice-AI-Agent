import { beforeEach, describe, expect, it, vi } from "vitest";

import type { VoiceClientHandlers } from "@/lib/webrtc/voice-client";
import { makeStore } from "@/store";

type MockClient = {
  handlers: VoiceClientHandlers;
  isLive: boolean;
  start: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
};

const mocks = vi.hoisted(() => ({
  instances: [] as MockClient[],
  nextStart: null as null | (() => Promise<void>),
}));

vi.mock("@/lib/webrtc/voice-client", () => ({
  VoiceClient: class implements MockClient {
    isLive = false;
    start = vi.fn(async () => {
      if (mocks.nextStart) {
        await mocks.nextStart();
      }
      this.isLive = true;
    });
    stop = vi.fn(() => {
      this.isLive = false;
    });

    constructor(public handlers: VoiceClientHandlers) {
      mocks.instances.push(this);
    }
  },
}));

beforeEach(() => {
  mocks.instances.length = 0;
  mocks.nextStart = null;
});

describe("voice effects", () => {
  it("start moves connecting then live", async () => {
    const store = makeStore();

    await store.dispatch.voice.start();

    expect(mocks.instances).toHaveLength(1);
    expect(store.getState().voice).toMatchObject({
      status: "live",
      error: null,
    });
  });

  it("start failure is stored as an error", async () => {
    mocks.nextStart = async () => {
      throw new Error("Microphone permission was denied");
    };
    const store = makeStore();

    await store.dispatch.voice.start();

    expect(store.getState().voice).toMatchObject({
      status: "error",
      error: "Microphone permission was denied",
    });
  });

  it("ignores start while a session is connecting or live", async () => {
    const store = makeStore();

    await store.dispatch.voice.start();
    await store.dispatch.voice.start();

    expect(mocks.instances).toHaveLength(1);
  });

  it("can start again after a failure", async () => {
    mocks.nextStart = async () => {
      throw new Error("boom");
    };
    const store = makeStore();
    await store.dispatch.voice.start();

    mocks.nextStart = null;
    await store.dispatch.voice.start();

    expect(mocks.instances).toHaveLength(2);
    expect(store.getState().voice.status).toBe("live");
  });

  it("turns client events into state updates", async () => {
    const store = makeStore();
    await store.dispatch.voice.start();
    const { handlers } = mocks.instances[0];

    handlers.onEvent({ type: "transcript", text: "hel", isFinal: false });
    handlers.onEvent({ type: "state", state: "thinking" });
    handlers.onEvent({ type: "transcript", text: "hello", isFinal: true });

    expect(store.getState().voice).toMatchObject({
      agentState: "thinking",
      partialText: "",
      transcripts: [{ id: 1, text: "hello" }],
    });
  });

  it("a lost connection becomes an error", async () => {
    const store = makeStore();
    await store.dispatch.voice.start();

    mocks.instances[0].handlers.onDisconnected(
      new Error("The connection to the server was lost"),
    );

    expect(store.getState().voice).toMatchObject({
      status: "error",
      error: "The connection to the server was lost",
    });
  });

  it("stop closes the client and goes idle", async () => {
    const store = makeStore();
    await store.dispatch.voice.start();

    store.dispatch.voice.stop();

    expect(mocks.instances[0].stop).toHaveBeenCalled();
    expect(store.getState().voice.status).toBe("idle");
  });

  it("stop during connecting never ends up live", async () => {
    let release: () => void = () => undefined;
    mocks.nextStart = () => new Promise<void>((resolve) => (release = resolve));
    const store = makeStore();
    const starting = store.dispatch.voice.start();

    store.dispatch.voice.stop();
    release();
    await starting;

    expect(store.getState().voice.status).toBe("idle");
  });

  it("two stores do not share a client", async () => {
    const first = makeStore();
    const second = makeStore();

    await first.dispatch.voice.start();
    await second.dispatch.voice.start();

    expect(mocks.instances).toHaveLength(2);
  });
});
