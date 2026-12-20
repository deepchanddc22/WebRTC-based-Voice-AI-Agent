import {
  fetchIceServers,
  sendOffer,
  SignalingError,
} from "@/lib/webrtc/signaling";
import { parseVoiceEvent, type VoiceEvent } from "@/lib/webrtc/voice-events";

const ICE_GATHERING_TIMEOUT_MS = 3_000;
const CHANNEL_OPEN_TIMEOUT_MS = 10_000;

export class VoiceClientError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "VoiceClientError";
  }
}

export type VoiceClientHandlers = {
  onEvent: (event: VoiceEvent) => void;
  onDisconnected: (error: VoiceClientError) => void;
};

export type VoiceClientOptions = {
  iceServers?: RTCIceServer[];
  fetchIceServers?: typeof fetchIceServers;
  createPeerConnection?: (configuration: RTCConfiguration) => RTCPeerConnection;
  getUserMedia?: (constraints: MediaStreamConstraints) => Promise<MediaStream>;
  sendOffer?: typeof sendOffer;
  createAudioElement?: () => HTMLAudioElement;
};

type ClientState = "idle" | "starting" | "live" | "stopped";

const AUDIO_CONSTRAINTS: MediaStreamConstraints = {
  audio: {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
  },
};

function waitForIceGathering(
  peer: RTCPeerConnection,
  timeoutMs: number,
): Promise<void> {
  if (peer.iceGatheringState === "complete") {
    return Promise.resolve();
  }

  return new Promise((resolve) => {
    const finish = () => {
      clearTimeout(timer);
      peer.removeEventListener("icegatheringstatechange", onChange);
      resolve();
    };
    const onChange = () => {
      if (peer.iceGatheringState === "complete") {
        finish();
      }
    };
    const timer = setTimeout(finish, timeoutMs);

    peer.addEventListener("icegatheringstatechange", onChange);
  });
}

function waitForChannelOpen(
  channel: RTCDataChannel,
  timeoutMs: number,
): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(
      () =>
        reject(new VoiceClientError("The voice channel did not open in time")),
      timeoutMs,
    );

    channel.onopen = () => {
      clearTimeout(timer);
      resolve();
    };
    channel.onclose = () => {
      clearTimeout(timer);
      reject(new VoiceClientError("The voice channel closed before it opened"));
    };
  });
}

function toVoiceClientError(error: unknown): VoiceClientError {
  if (error instanceof VoiceClientError) {
    return error;
  }
  if (error instanceof SignalingError) {
    return new VoiceClientError(error.message);
  }
  if (error instanceof DOMException && error.name === "NotAllowedError") {
    return new VoiceClientError("Microphone permission was denied");
  }
  if (error instanceof DOMException && error.name === "NotFoundError") {
    return new VoiceClientError("No microphone was found");
  }

  return new VoiceClientError("Could not start the voice session");
}

export class VoiceClient {
  private state: ClientState = "idle";
  private stream: MediaStream | null = null;
  private peer: RTCPeerConnection | null = null;
  private channel: RTCDataChannel | null = null;
  private audio: HTMLAudioElement | null = null;
  private readonly abort = new AbortController();

  constructor(
    private readonly handlers: VoiceClientHandlers,
    private readonly options: VoiceClientOptions = {},
  ) {}

  private get isStopped(): boolean {
    return this.state === "stopped";
  }

  get isLive(): boolean {
    return this.state === "live";
  }

  async start(): Promise<void> {
    if (this.state !== "idle") {
      throw new VoiceClientError("The voice session was already started");
    }
    this.state = "starting";

    try {
      const getUserMedia =
        this.options.getUserMedia ??
        ((constraints) => navigator.mediaDevices.getUserMedia(constraints));
      const stream = await getUserMedia(AUDIO_CONSTRAINTS);
      this.stream = stream;
      this.throwIfStopped();

      const iceServers = await this.loadIceServers();
      this.throwIfStopped();

      const peer = this.createPeer(iceServers);
      stream.getAudioTracks().forEach((track) => peer.addTrack(track, stream));

      const channel = peer.createDataChannel("events");
      this.channel = channel;
      channel.onmessage = (message) => this.handleMessage(message.data);
      const opened = waitForChannelOpen(channel, CHANNEL_OPEN_TIMEOUT_MS);
      opened.catch(() => undefined);

      await peer.setLocalDescription(await peer.createOffer());
      await waitForIceGathering(peer, ICE_GATHERING_TIMEOUT_MS);
      this.throwIfStopped();

      const offer = peer.localDescription;
      if (!offer) {
        throw new VoiceClientError("Could not create a connection offer");
      }
      const send = this.options.sendOffer ?? sendOffer;
      const answer = await send(offer, { signal: this.abort.signal });
      this.throwIfStopped();

      await peer.setRemoteDescription(answer);
      await opened;
      this.throwIfStopped();

      channel.onclose = () => this.handleLost("The voice channel closed");
      this.state = "live";
    } catch (error) {
      const cancelled = this.isStopped;
      this.teardown();
      if (!cancelled) {
        throw toVoiceClientError(error);
      }
    }
  }

  stop(): void {
    this.state = "stopped";
    this.abort.abort();
    this.teardown();
  }

  private async loadIceServers(): Promise<RTCIceServer[]> {
    if (this.options.iceServers) {
      return this.options.iceServers;
    }
    const load = this.options.fetchIceServers ?? fetchIceServers;

    return load(this.abort.signal);
  }

  private createPeer(iceServers: RTCIceServer[]): RTCPeerConnection {
    const configuration: RTCConfiguration = { iceServers };
    const create =
      this.options.createPeerConnection ??
      ((config) => new RTCPeerConnection(config));
    const peer = create(configuration);

    peer.ontrack = (event) => this.handleRemoteTrack(event);
    peer.onconnectionstatechange = () => {
      if (peer.connectionState === "failed") {
        this.handleLost("The connection to the server was lost");
      }
    };
    this.peer = peer;

    return peer;
  }

  private handleRemoteTrack(event: RTCTrackEvent): void {
    if (event.track.kind !== "audio" || this.isStopped) {
      return;
    }
    const create = this.options.createAudioElement ?? (() => new Audio());
    const audio = this.audio ?? create();
    audio.autoplay = true;
    audio.srcObject = event.streams[0] ?? new MediaStream([event.track]);
    this.audio = audio;
    audio.play().catch(() => undefined);
  }

  private handleMessage(data: unknown): void {
    const event = parseVoiceEvent(data);

    if (event) {
      this.handlers.onEvent(event);
    }
  }

  private handleLost(message: string): void {
    if (this.state !== "live") {
      return;
    }
    this.state = "stopped";
    this.teardown();
    this.handlers.onDisconnected(new VoiceClientError(message));
  }

  private throwIfStopped(): void {
    if (this.isStopped) {
      throw new VoiceClientError("The voice session was stopped");
    }
  }

  private teardown(): void {
    if (this.channel) {
      this.channel.onopen = null;
      this.channel.onclose = null;
      this.channel.onmessage = null;
      this.channel.close();
    }
    if (this.audio) {
      this.audio.pause();
      this.audio.srcObject = null;
      this.audio = null;
    }
    if (this.peer) {
      this.peer.ontrack = null;
      this.peer.onconnectionstatechange = null;
      this.peer.close();
    }
    this.stream?.getTracks().forEach((track) => track.stop());
    this.channel = null;
    this.peer = null;
    this.stream = null;
  }
}
