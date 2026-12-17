import type { StageKind } from "@/lib/voice-view";

const BAR_COUNT = 47;

const BARS = Array.from({ length: BAR_COUNT }, (_, index) => {
  const position = index / (BAR_COUNT - 1);
  const envelope = Math.pow(Math.sin(position * Math.PI), 1.4);
  const ripple = 0.55 + 0.45 * Math.abs(Math.sin(index * 1.7));

  return {
    height: Math.max(0.06, envelope * ripple),
    delay: `${((index * 0.37) % 1.1).toFixed(2)}s`,
    duration: `${(0.7 + ((index * 0.13) % 0.5)).toFixed(2)}s`,
  };
});

function getBarClass(kind: StageKind): string {
  switch (kind) {
    case "speaking":
      return "animate-bar bg-gradient-to-t from-indigo-500 via-violet-400 to-fuchsia-400 shadow-[0_0_12px_rgb(139_92_246/0.3)] motion-reduce:animate-none";
    case "thinking":
    case "connecting":
      return "animate-dot bg-gradient-to-t from-indigo-500 to-cyan-300 motion-reduce:animate-none";
    case "listening":
      return "bg-gradient-to-t from-indigo-500/70 to-cyan-300/70";
    case "error":
      return "bg-rose-400/60";
    case "idle":
      return "bg-zinc-200";
  }
}

export function Waveform({ kind }: { kind: StageKind }) {
  const isFlat = kind === "idle" || kind === "error" || kind === "listening";
  const barClass = getBarClass(kind);

  return (
    <div aria-hidden="true" className="flex h-36 w-full items-center gap-[3px]">
      {BARS.map((bar, index) => (
        <span
          key={index}
          style={{
            height: `${(isFlat ? 0.06 : bar.height) * 100}%`,
            animationDelay: bar.delay,
            animationDuration: bar.duration,
          }}
          className={`min-h-1 flex-1 rounded-full transition-[height] duration-500 ${barClass}`}
        />
      ))}
    </div>
  );
}
