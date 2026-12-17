import { CallButton } from "@/components/CallButton";
import { Conversation } from "@/components/Conversation";
import { AlertIcon } from "@/components/icons";
import { Waveform } from "@/components/Waveform";
import { getStageView } from "@/lib/voice-view";
import type { VoiceState } from "@/store/models/voice";

type VoicePanelProps = {
  voice: VoiceState;
  onStart: () => void;
  onStop: () => void;
};

export function VoicePanel({ voice, onStart, onStop }: VoicePanelProps) {
  const stage = getStageView(voice);
  const isLive = voice.status === "live";

  return (
    <section
      aria-labelledby="voice-heading"
      className="grid w-full max-w-5xl gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]"
    >
      <div className="relative flex min-h-[26rem] flex-col items-center justify-center py-4 lg:min-h-[36rem]">
        <h1
          id="voice-heading"
          className="absolute left-0 top-2 text-sm font-medium tracking-[0.2em] text-zinc-500 uppercase"
        >
          VoiceBot
        </h1>

        <div className="flex w-full max-w-md flex-col items-center gap-9">
          <Waveform kind={stage.kind} />
          <div role="status" className="text-center">
            <p className="bg-gradient-to-b from-zinc-900 to-zinc-600 bg-clip-text text-3xl font-semibold tracking-tight text-transparent">
              {stage.title}
            </p>
            <p className="mt-1.5 text-sm text-zinc-500">{stage.hint}</p>
          </div>
          {voice.error ? (
            <p
              role="alert"
              className="flex items-start gap-2 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800 ring-1 ring-rose-200"
            >
              <AlertIcon className="mt-0.5 size-4 shrink-0" />
              {voice.error}
            </p>
          ) : null}
          <CallButton status={voice.status} onStart={onStart} onStop={onStop} />
        </div>
      </div>

      <aside className="flex h-[26rem] flex-col overflow-hidden rounded-3xl bg-white shadow-xl shadow-indigo-900/10 ring-1 ring-zinc-200 lg:h-[36rem]">
        <div className="flex items-center justify-between border-b border-zinc-200 px-5 py-4">
          <h2 className="text-sm font-medium text-zinc-800">Conversation</h2>
          <span className="flex items-center gap-2 text-xs text-zinc-500">
            <span
              className={`size-2 rounded-full ${isLive ? "bg-emerald-500 shadow-[0_0_8px_rgb(16_185_129/0.6)]" : "bg-zinc-300"}`}
            />
            {isLive ? "Live" : "Offline"}
          </span>
        </div>
        <Conversation
          transcripts={voice.transcripts}
          partialText={voice.partialText}
          isLive={isLive}
        />
      </aside>
    </section>
  );
}
