"use client";

import { useEffect, useRef } from "react";

import { MicIcon, WaveformIcon } from "@/components/icons";
import type { TranscriptEntry } from "@/store/models/voice";

type ConversationProps = {
  transcripts: TranscriptEntry[];
  partialText: string;
  isLive: boolean;
};

function AgentAvatar() {
  return (
    <span className="mt-1 flex size-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-white shadow-[0_0_12px_rgb(139_92_246/0.35)]">
      <WaveformIcon className="size-4" />
    </span>
  );
}

function Message({ entry }: { entry: TranscriptEntry }) {
  const isAgent = entry.role === "agent";

  return (
    <li
      className={`flex animate-rise gap-2.5 motion-reduce:animate-none ${isAgent ? "" : "flex-row-reverse"}`}
    >
      {isAgent ? <AgentAvatar /> : null}
      <div
        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed ${
          isAgent
            ? "rounded-tl-md bg-zinc-100 text-zinc-900"
            : "rounded-tr-md bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-md shadow-indigo-500/25"
        }`}
      >
        <span className="sr-only">{isAgent ? "Assistant: " : "You: "}</span>
        {entry.text}
        {entry.interrupted ? (
          <span className="mt-1 block text-xs opacity-60">Interrupted</span>
        ) : null}
      </div>
    </li>
  );
}

function EmptyState({ isLive }: { isLive: boolean }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
      <span className="flex size-12 items-center justify-center rounded-full bg-zinc-100 text-zinc-400">
        <MicIcon className="size-6" />
      </span>
      <p className="max-w-60 text-sm text-zinc-500">
        {isLive
          ? "Say something and your conversation will appear here."
          : "Your conversation will appear here once you start."}
      </p>
    </div>
  );
}

export function Conversation({
  transcripts,
  partialText,
  isLive,
}: ConversationProps) {
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = scroller.current;
    if (element) {
      element.scrollTop = element.scrollHeight;
    }
  }, [transcripts.length, partialText]);

  const isEmpty = transcripts.length === 0 && !partialText;

  return (
    <div
      ref={scroller}
      role="log"
      aria-label="Conversation"
      aria-live="polite"
      className="min-h-0 flex-1 overflow-y-auto px-5 py-5"
    >
      {isEmpty ? (
        <EmptyState isLive={isLive} />
      ) : (
        <ol className="flex flex-col gap-3">
          {transcripts.map((entry) => (
            <Message key={entry.id} entry={entry} />
          ))}
          {partialText ? (
            <li className="flex flex-row-reverse">
              <p className="max-w-[80%] rounded-2xl rounded-tr-md border border-dashed border-indigo-300 px-4 py-2.5 text-[15px] text-zinc-500">
                {partialText}
              </p>
            </li>
          ) : null}
        </ol>
      )}
    </div>
  );
}
