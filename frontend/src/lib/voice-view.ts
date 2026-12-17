import type { VoiceState } from "@/store/models/voice";

export type StageKind =
  "idle" | "connecting" | "listening" | "thinking" | "speaking" | "error";

export type StageView = {
  kind: StageKind;
  title: string;
  hint: string;
};

const LIVE_VIEWS: Record<"listening" | "thinking" | "speaking", StageView> = {
  listening: {
    kind: "listening",
    title: "Listening",
    hint: "Go ahead, I'm all ears.",
  },
  thinking: {
    kind: "thinking",
    title: "Thinking",
    hint: "Working on your answer.",
  },
  speaking: {
    kind: "speaking",
    title: "Speaking",
    hint: "Talk any time to interrupt.",
  },
};

export function getStageView(voice: VoiceState): StageView {
  switch (voice.status) {
    case "connecting":
      return {
        kind: "connecting",
        title: "Connecting",
        hint: "Setting up a secure voice connection.",
      };
    case "live":
      return LIVE_VIEWS[voice.agentState ?? "listening"];
    case "error":
      return {
        kind: "error",
        title: "Connection lost",
        hint: "Start a new conversation to try again.",
      };
    case "idle":
      return {
        kind: "idle",
        title: "Ready when you are",
        hint: "Start a conversation and speak naturally.",
      };
  }
}
