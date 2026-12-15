"use client";

import { useEffect } from "react";

import { VoicePanel } from "@/components/VoicePanel";
import { useAppDispatch, useAppSelector } from "@/store/hooks";

export function VoiceConsole() {
  const dispatch = useAppDispatch();
  const voice = useAppSelector((state) => state.voice);

  useEffect(() => {
    return () => {
      dispatch.voice.stop();
    };
  }, [dispatch]);

  return (
    <VoicePanel
      voice={voice}
      onStart={() => void dispatch.voice.start()}
      onStop={() => dispatch.voice.stop()}
    />
  );
}
