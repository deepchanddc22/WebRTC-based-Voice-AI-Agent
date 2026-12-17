import { MicIcon, StopIcon } from "@/components/icons";
import type { VoiceStatus } from "@/store/models/voice";

type CallButtonProps = {
  status: VoiceStatus;
  onStart: () => void;
  onStop: () => void;
};

const BASE =
  "inline-flex min-w-60 items-center justify-center gap-2.5 rounded-full px-8 py-4 text-base font-semibold text-white transition hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-violet-400 disabled:cursor-not-allowed disabled:opacity-60 disabled:hover:translate-y-0";

export function CallButton({ status, onStart, onStop }: CallButtonProps) {
  if (status === "live") {
    return (
      <button
        type="button"
        onClick={onStop}
        className={`${BASE} bg-zinc-900 shadow-lg shadow-zinc-900/20 hover:bg-rose-600`}
      >
        <StopIcon className="size-5" />
        End conversation
      </button>
    );
  }

  return (
    <button
      type="button"
      onClick={onStart}
      disabled={status === "connecting"}
      className={`${BASE} bg-gradient-to-r from-indigo-500 via-violet-500 to-fuchsia-500 shadow-[0_10px_30px_-8px_rgb(124_58_237/0.6)] hover:shadow-[0_14px_36px_-6px_rgb(124_58_237/0.75)]`}
    >
      <MicIcon className="size-5" />
      {status === "connecting"
        ? "Connecting…"
        : status === "error"
          ? "Try again"
          : "Start conversation"}
    </button>
  );
}
