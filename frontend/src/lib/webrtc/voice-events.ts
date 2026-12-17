import type { AgentState, TurnTimings } from "@/store/models/voice";

export type VoiceEvent =
  | { type: "transcript"; text: string; isFinal: boolean }
  | { type: "reply"; text: string }
  | { type: "state"; state: AgentState }
  | { type: "interrupt"; spokenText: string }
  | { type: "timings"; timings: TurnTimings }
  | { type: "error"; message: string };

const AGENT_STATES: readonly string[] = ["listening", "thinking", "speaking"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isAgentState(value: unknown): value is AgentState {
  return typeof value === "string" && AGENT_STATES.includes(value);
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

export function parseVoiceEvent(raw: unknown): VoiceEvent | null {
  if (typeof raw !== "string") {
    return null;
  }

  let message: unknown;
  try {
    message = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!isRecord(message)) {
    return null;
  }

  switch (message.type) {
    case "transcript":
      return typeof message.text === "string" &&
        typeof message.is_final === "boolean"
        ? { type: "transcript", text: message.text, isFinal: message.is_final }
        : null;
    case "reply":
      return typeof message.text === "string"
        ? { type: "reply", text: message.text }
        : null;
    case "state":
      return isAgentState(message.state)
        ? { type: "state", state: message.state }
        : null;
    case "interrupt":
      return typeof message.spoken_text === "string"
        ? { type: "interrupt", spokenText: message.spoken_text }
        : null;
    case "timings":
      return isNumber(message.llm_first_token_ms) &&
        isNumber(message.tts_first_audio_ms) &&
        isNumber(message.first_audio_sent_ms)
        ? {
            type: "timings",
            timings: {
              llmFirstTokenMs: message.llm_first_token_ms,
              ttsFirstAudioMs: message.tts_first_audio_ms,
              firstAudioSentMs: message.first_audio_sent_ms,
            },
          }
        : null;
    case "error":
      return typeof message.message === "string"
        ? { type: "error", message: message.message }
        : null;
    default:
      return null;
  }
}
