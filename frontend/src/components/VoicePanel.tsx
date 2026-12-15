import type { AgentState, VoiceState, VoiceStatus } from "@/store/models/voice";

type VoicePanelProps = {
  voice: VoiceState;
  onStart: () => void;
  onStop: () => void;
};

const STATUS_LABELS: Record<VoiceStatus, string> = {
  idle: "Ready",
  connecting: "Connecting…",
  live: "Connected",
  error: "Disconnected",
};

const AGENT_LABELS: Record<AgentState, string> = {
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
};

const BUTTON_LABELS: Record<VoiceStatus, string> = {
  idle: "Start conversation",
  connecting: "Connecting…",
  live: "End conversation",
  error: "Try again",
};

export function VoicePanel({ voice, onStart, onStop }: VoicePanelProps) {
  const isLive = voice.status === "live";
  const isConnecting = voice.status === "connecting";
  const statusText =
    isLive && voice.agentState
      ? AGENT_LABELS[voice.agentState]
      : STATUS_LABELS[voice.status];

  return (
    <section
      aria-labelledby="voice-heading"
      className="flex w-full max-w-2xl flex-col gap-6"
    >
      <div className="flex items-center justify-between gap-4">
        <h1 id="voice-heading" className="text-2xl font-semibold">
          Voice agent
        </h1>
        <p role="status" className="text-sm text-zinc-600 dark:text-zinc-400">
          {statusText}
        </p>
      </div>

      <button
        type="button"
        onClick={isLive ? onStop : onStart}
        disabled={isConnecting}
        className="self-start rounded-full bg-zinc-900 px-6 py-3 font-medium text-white transition hover:bg-zinc-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-300"
      >
        {BUTTON_LABELS[voice.status]}
      </button>

      {voice.error ? (
        <p
          role="alert"
          className="rounded-lg bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950 dark:text-red-200"
        >
          {voice.error}
        </p>
      ) : null}

      {voice.timings ? (
        <p
          aria-label="Latency of the last answer"
          className="font-mono text-xs text-zinc-600 dark:text-zinc-400"
        >
          Last answer: model first word {voice.timings.llmFirstTokenMs} ms ·
          voice ready {voice.timings.ttsFirstAudioMs} ms · audio sent{" "}
          {voice.timings.firstAudioSentMs} ms after you stopped
        </p>
      ) : null}

      <div
        role="log"
        aria-label="Conversation"
        className="min-h-48 rounded-lg border border-zinc-200 p-4 dark:border-zinc-800"
      >
        {voice.transcripts.length === 0 && !voice.partialText ? (
          <p className="text-sm text-zinc-500">
            {isLive ? "Say something…" : "Your conversation will appear here."}
          </p>
        ) : null}
        <ol className="flex flex-col gap-2">
          {voice.transcripts.map((entry) => (
            <li
              key={entry.id}
              className={
                entry.role === "agent"
                  ? "self-start rounded-lg bg-zinc-100 px-3 py-2 dark:bg-zinc-800"
                  : "self-end rounded-lg bg-blue-600 px-3 py-2 text-white"
              }
            >
              <span className="sr-only">
                {entry.role === "agent" ? "Agent: " : "You: "}
              </span>
              {entry.text}
              {entry.interrupted ? (
                <span className="ml-2 text-xs opacity-70">(interrupted)</span>
              ) : null}
            </li>
          ))}
        </ol>
        {voice.partialText ? (
          <p className="mt-2 text-zinc-500 italic">{voice.partialText}</p>
        ) : null}
      </div>
    </section>
  );
}
