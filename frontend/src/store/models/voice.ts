import { createModel } from "@rematch/core";

import { VoiceClient } from "@/lib/webrtc/voice-client";
import type { VoiceEvent } from "@/lib/webrtc/voice-events";
import type { RootModel } from "@/store/models";

export const MAX_TRANSCRIPTS = 200;

export type VoiceStatus = "idle" | "connecting" | "live" | "error";
export type AgentState = "listening" | "thinking" | "speaking";

export type TranscriptEntry = {
  id: number;
  role: "user" | "agent";
  text: string;
};

export type VoiceState = {
  status: VoiceStatus;
  error: string | null;
  agentState: AgentState | null;
  partialText: string;
  transcripts: TranscriptEntry[];
  nextTranscriptId: number;
};

type VoiceEffects = {
  start: () => Promise<void>;
  stop: () => void;
};

export const initialVoiceState: VoiceState = {
  status: "idle",
  error: null,
  agentState: null,
  partialText: "",
  transcripts: [],
  nextTranscriptId: 1,
};

function appendEntry(
  state: VoiceState,
  role: TranscriptEntry["role"],
  text: string,
): VoiceState {
  const entry: TranscriptEntry = { id: state.nextTranscriptId, role, text };

  return {
    ...state,
    transcripts: [...state.transcripts, entry].slice(-MAX_TRANSCRIPTS),
    nextTranscriptId: state.nextTranscriptId + 1,
  };
}

export const voice = createModel<RootModel>()({
  state: initialVoiceState,
  reducers: {
    connecting: (): VoiceState => ({
      ...initialVoiceState,
      status: "connecting",
    }),
    connected: (state): VoiceState => ({
      ...state,
      status: "live",
      error: null,
      agentState: state.agentState ?? "listening",
    }),
    failed: (state, message: string): VoiceState => ({
      ...state,
      status: "error",
      error: message,
      agentState: null,
      partialText: "",
    }),
    stopped: (state): VoiceState => ({
      ...state,
      status: "idle",
      agentState: null,
      partialText: "",
    }),
    agentStateChanged: (state, agentState: AgentState): VoiceState => ({
      ...state,
      agentState,
    }),
    transcriptReceived: (
      state,
      payload: { text: string; isFinal: boolean },
    ): VoiceState => {
      if (!payload.isFinal) {
        return { ...state, partialText: payload.text };
      }

      return appendEntry({ ...state, partialText: "" }, "user", payload.text);
    },
    replyReceived: (state, text: string): VoiceState =>
      appendEntry(state, "agent", text),
  },
  effects: (dispatch): VoiceEffects => {
    let client: VoiceClient | null = null;

    function handleEvent(event: VoiceEvent): void {
      switch (event.type) {
        case "transcript":
          dispatch.voice.transcriptReceived({
            text: event.text,
            isFinal: event.isFinal,
          });
          break;
        case "reply":
          dispatch.voice.replyReceived(event.text);
          break;
        case "state":
          dispatch.voice.agentStateChanged(event.state);
          break;
        case "interrupt":
          break;
      }
    }

    return {
      async start() {
        if (client !== null) {
          return;
        }
        dispatch.voice.connecting();

        const current = new VoiceClient({
          onEvent: handleEvent,
          onDisconnected: (error) => {
            if (client === current) {
              client = null;
              dispatch.voice.failed(error.message);
            }
          },
        });
        client = current;

        try {
          await current.start();
          if (client === current && current.isLive) {
            dispatch.voice.connected();
          }
        } catch (error) {
          if (client === current) {
            client = null;
            dispatch.voice.failed(
              error instanceof Error ? error.message : "Could not start",
            );
          }
        }
      },

      stop() {
        client?.stop();
        client = null;
        dispatch.voice.stopped();
      },
    };
  },
});
