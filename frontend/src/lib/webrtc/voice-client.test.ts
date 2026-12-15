import { afterEach, describe, expect, it, vi } from "vitest";

import { SignalingError } from "@/lib/webrtc/signaling";
import {
  VoiceClient,
  VoiceClientError,
  type VoiceClientHandlers,
} from "@/lib/webrtc/voice-client";

class FakeChannel {
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onmessage: ((message: { data: unknown }) => void) | null = null;
  closed = false;

  close() {
    this.closed = true;
  }
}

class FakePeer {
  channel = new FakeChannel();
  tracks: unknown[] = [];
  localDescription: RTCSessionDescriptionInit | null = null;
  remoteDescription: RTCSessionDescriptionInit | null = null;
  iceGatheringState = "complete";
  connectionState = "new";
  onconnectionstatechange: (() => void) | null = null;
  ontrack: ((event: unknown) => void) | null = null;
  closed = false;
  opensOnAnswer = true;

  addTrack(track: unknown) {
    this.tracks.push(track);
  }

  createDataChannel() {
    return this.channel;
  }

  async createOffer() {
    return { type: "offer" as const, sdp: "offer-sdp" };
  }

  async setLocalDescription(description: RTCSessionDescriptionInit) {
    this.localDescription = description;
  }

  async setRemoteDescription(description: RTCSessionDescriptionInit) {
    this.remoteDescription = description;
    if (this.opensOnAnswer) {
      queueMicrotask(() => this.channel.onopen?.());
    }
  }

  addEventListener() {}

  removeEventListener() {}

  close() {
    this.closed = true;
  }
}

function makeStream() {
  const track = { stop: vi.fn() };
  const stream = { getAudioTracks: () => [track], getTracks: () => [track] };

  return { track, stream: stream as unknown as MediaStream };
}

const answer: RTCSessionDescriptionInit = { type: "answer", sdp: "answer-sdp" };

function makeClient(
  overrides: Partial<ConstructorParameters<typeof VoiceClient>[1]> = {},
) {
  const peer = new FakePeer();
  const { track, stream } = makeStream();
  const handlers: VoiceClientHandlers = {
    onEvent: vi.fn(),
    onDisconnected: vi.fn(),
  };
  const sendOffer = vi.fn().mockResolvedValue(answer);
  const client = new VoiceClient(handlers, {
    createPeerConnection: () => peer as unknown as RTCPeerConnection,
    getUserMedia: vi.fn().mockResolvedValue(stream),
    sendOffer,
    ...overrides,
  });

  return { client, peer, track, handlers, sendOffer };
}

afterEach(() => {
  vi.useRealTimers();
});

describe("VoiceClient", () => {
  it("starts: sends the mic, posts the offer, applies the answer and goes live", async () => {
    const { client, peer, track, sendOffer } = makeClient();

    await client.start();

    expect(client.isLive).toBe(true);
    expect(peer.tracks).toEqual([track]);
    expect(sendOffer.mock.calls[0][0]).toEqual({
      type: "offer",
      sdp: "offer-sdp",
    });
    expect(peer.remoteDescription).toEqual(answer);
  });

  it("forwards valid events and ignores invalid ones", async () => {
    const { client, peer, handlers } = makeClient();
    await client.start();

    peer.channel.onmessage?.({ data: '{"type":"state","state":"speaking"}' });
    peer.channel.onmessage?.({ data: "garbage" });

    expect(handlers.onEvent).toHaveBeenCalledTimes(1);
    expect(handlers.onEvent).toHaveBeenCalledWith({
      type: "state",
      state: "speaking",
    });
  });

  it("explains a denied microphone and creates no connection", async () => {
    const create = vi.fn();
    const { client } = makeClient({
      getUserMedia: vi
        .fn()
        .mockRejectedValue(new DOMException("denied", "NotAllowedError")),
      createPeerConnection: create,
    });

    await expect(client.start()).rejects.toThrow(
      "Microphone permission was denied",
    );
    expect(create).not.toHaveBeenCalled();
  });

  it("releases the microphone and connection when signaling fails", async () => {
    const { client, peer, track } = makeClient({
      sendOffer: vi
        .fn()
        .mockRejectedValue(
          new SignalingError("DEEPGRAM_API_KEY is not set", 503),
        ),
    });

    await expect(client.start()).rejects.toThrow("DEEPGRAM_API_KEY is not set");

    expect(track.stop).toHaveBeenCalled();
    expect(peer.closed).toBe(true);
    expect(peer.channel.closed).toBe(true);
    expect(client.isLive).toBe(false);
  });

  it("stop during start cancels quietly and releases everything", async () => {
    let rejectOffer: (reason: unknown) => void = () => undefined;
    const pendingOffer = vi.fn(
      () =>
        new Promise<RTCSessionDescriptionInit>(
          (_resolve, reject) => (rejectOffer = reject),
        ),
    );
    const { client, peer, track } = makeClient({ sendOffer: pendingOffer });
    const starting = client.start();
    await vi.waitFor(() => expect(pendingOffer).toHaveBeenCalled());

    client.stop();
    rejectOffer(new DOMException("aborted", "AbortError"));

    await expect(starting).resolves.toBeUndefined();
    expect(client.isLive).toBe(false);
    expect(track.stop).toHaveBeenCalled();
    expect(peer.closed).toBe(true);
  });

  it("reports a lost connection once and tears down", async () => {
    const { client, peer, track, handlers } = makeClient();
    await client.start();

    peer.connectionState = "failed";
    peer.onconnectionstatechange?.();

    expect(handlers.onDisconnected).toHaveBeenCalledTimes(1);
    expect(handlers.onDisconnected).toHaveBeenCalledWith(
      expect.any(VoiceClientError),
    );
    expect(track.stop).toHaveBeenCalled();
    expect(client.isLive).toBe(false);
  });

  it("reports a closed channel as a lost connection", async () => {
    const { client, peer, handlers } = makeClient();
    await client.start();

    peer.channel.onclose?.();

    expect(handlers.onDisconnected).toHaveBeenCalledTimes(1);
  });

  it("does not report a disconnect after a deliberate stop", async () => {
    const { client, peer, handlers } = makeClient();
    await client.start();

    client.stop();
    peer.onconnectionstatechange?.();
    peer.channel.onclose?.();

    expect(handlers.onDisconnected).not.toHaveBeenCalled();
    expect(peer.closed).toBe(true);
  });

  it("refuses to start twice", async () => {
    const { client } = makeClient();
    await client.start();

    await expect(client.start()).rejects.toThrow("already started");
  });

  it("fails when the voice channel never opens", async () => {
    vi.useFakeTimers();
    const { client, peer } = makeClient();
    peer.opensOnAnswer = false;
    const starting = client.start();
    const outcome = starting.catch((error: unknown) => error);

    await vi.advanceTimersByTimeAsync(10_001);

    expect(await outcome).toMatchObject({
      message: "The voice channel did not open in time",
    });
    expect(peer.closed).toBe(true);
  });

  describe("remote audio", () => {
    function makeAudio() {
      return {
        autoplay: false,
        srcObject: null as unknown,
        play: vi.fn().mockResolvedValue(undefined),
        pause: vi.fn(),
      };
    }

    it("plays the remote audio track and releases it on stop", async () => {
      const audio = makeAudio();
      const { client, peer } = makeClient({
        createAudioElement: () => audio as unknown as HTMLAudioElement,
      });
      await client.start();
      const remote = { id: "remote" };

      peer.ontrack?.({ track: { kind: "audio" }, streams: [remote] });

      expect(audio.srcObject).toBe(remote);
      expect(audio.autoplay).toBe(true);
      expect(audio.play).toHaveBeenCalledOnce();

      client.stop();

      expect(audio.pause).toHaveBeenCalledOnce();
      expect(audio.srcObject).toBeNull();
    });

    it("ignores remote tracks that are not audio", async () => {
      const audio = makeAudio();
      const { client, peer } = makeClient({
        createAudioElement: () => audio as unknown as HTMLAudioElement,
      });
      await client.start();

      peer.ontrack?.({ track: { kind: "video" }, streams: [{}] });

      expect(audio.play).not.toHaveBeenCalled();
    });

    it("survives a blocked autoplay", async () => {
      const audio = makeAudio();
      audio.play.mockRejectedValue(
        new DOMException("blocked", "NotAllowedError"),
      );
      const { client, peer } = makeClient({
        createAudioElement: () => audio as unknown as HTMLAudioElement,
      });
      await client.start();

      expect(() =>
        peer.ontrack?.({ track: { kind: "audio" }, streams: [{}] }),
      ).not.toThrow();
    });
  });
});
