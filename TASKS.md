# VoiceBot build tasks

LLM: Groq, model `openai/gpt-oss-120b` (via `langchain-groq`). Blueprint: https://claude.ai/artifact/L1KrXu7RN5bpfKcUJNvDm1

Workflow: one task at a time. Say "ok" and the current task is ticked and the next one starts.
Every task is small, touches one or two files, and ends with a way to check it.

## Phase 0: Config
- [ ] 0.1 Add `deepgram_api_key`, `groq_api_key`, `groq_model` to `src/config/settings.py` and `.env.example` (check: app still starts)
- [ ] 0.2 Add `langgraph`, `langchain-groq`, `websockets`, `numpy`, `soxr` with `uv add`, refresh `uv.lock` (check: `make install` works)

## Phase 1: Signaling and transcripts (WebRTC mic to Flux)
- [ ] 1.1 `src/model/voice_event.py`: the JSON events sent over the data channel (`transcript`, `state`, `interrupt`)
- [ ] 1.2 `src/utils/audio.py`: resample 48 kHz frames to 16 kHz PCM16 mono (check: unit test with a generated sine)
- [ ] 1.3 `src/service/stt_service.py`: open the Flux WebSocket, send audio chunks, close cleanly
- [ ] 1.4 Same file: read `TurnInfo` messages and log every event name (this settles the start-of-turn question)
- [ ] 1.5 Same file: expose turn events as an async iterator of typed events
- [ ] 1.6 `src/service/webrtc_transport.py`: create the aiortc peer connection and return the SDP answer
- [ ] 1.7 Same file: receive the mic track and hand frames to a callback
- [ ] 1.8 Same file: accept the data channel and add `send_event`
- [ ] 1.9 `src/service/voice_session_service.py`: connect transport audio to the STT service
- [ ] 1.10 Session: send transcripts back on the data channel
- [ ] 1.11 `src/controller/webrtc_controller.py`: `POST /webrtc/offer`, registered in `register_route.py`
- [ ] 1.12 Frontend `lib/webrtc/signaling.ts`: post the offer, read the answer
- [ ] 1.13 `signaling.ts` hardening: request timeout (AbortController), typed `SignalingError`, validate the response shape
- [ ] 1.14 Install `@rematch/core`, `react-redux`, `redux`; typed store (`RootModel`) and typed hooks in `src/store`
- [ ] 1.15 `StoreProvider` client component, wired in `layout.tsx`
- [ ] 1.16 Rematch `voice` model: state (status, error, partial text, transcripts, agent state) and reducers, with tests
- [ ] 1.17 `voice-events.ts`: data channel event types and a runtime parser that rejects bad messages, with tests
- [ ] 1.18 `VoiceClient` class (no React): mic, peer connection, data channel, clean teardown, with tests
- [ ] 1.19 Rematch effects: start and stop wire `VoiceClient` to the model, errors handled, with tests
- [ ] 1.20 `page.tsx`: start/stop button, status, live transcript list (accessible)
- [ ] 1.21 End-to-end check: speak, see transcripts, read the event log

## Phase 2: Agent speaks (Aura-2 to browser)
- [ ] 2.1 `src/service/tts_service.py`: open the Aura-2 WebSocket, send `Speak` and `Flush`, yield audio bytes
- [ ] 2.2 `src/utils/audio.py`: resample 24 kHz PCM16 to 48 kHz in 20 ms frames
- [ ] 2.3 `webrtc_transport.py`: custom outgoing audio track with a queue (silence when empty)
- [ ] 2.4 Transport: `send_audio` and `clear_playback`
- [ ] 2.5 Session: a test route that speaks a fixed sentence (check: you hear it in the browser)
- [ ] 2.6 Frontend: attach the remote track to an audio element

## Phase 3: LangGraph brain (Groq)
- [ ] 3.1 `src/service/agent_service.py`: single-node graph with the Groq model and a short voice system prompt
- [ ] 3.2 Add an in-memory checkpointer keyed by session id
- [ ] 3.3 Stream tokens with `stream_mode="messages"` (check: print tokens in a script)
- [ ] 3.4 `src/utils/sentence_chunker.py`: token stream to sentence-sized chunks (with tests)
- [ ] 3.5 Session: on `EndOfTurn`, run the agent, chunk, send to TTS, `Flush` at the end
- [ ] 3.6 Send `state` events (`listening`, `thinking`, `speaking`) on the data channel
- [ ] 3.7 Frontend: show the state and the agent's reply text
- [ ] 3.8 End-to-end check: full spoken conversation

## Phase 4: Interruption
- [ ] 4.1 Session: detect user speech start while the agent is speaking
- [ ] 4.2 TTS service: send `Clear`
- [ ] 4.3 Session: cancel the running agent task
- [ ] 4.4 Transport: flush the outgoing track and send `interrupt`
- [ ] 4.5 Track how much of the reply was actually played (approximate by audio duration sent)
- [ ] 4.6 Trim the assistant message in graph state to the spoken part
- [ ] 4.7 End-to-end check: interrupt mid-sentence, the agent stops and answers the new question

## Phase 5: Latency and hardening
- [ ] 5.1 Timing marks per turn: end of speech, first LLM token, first TTS byte, first audio sent
- [ ] 5.2 Send the timings to the browser and show them
- [ ] 5.3 Tune `eot_threshold` and the chunker from the numbers
- [ ] 5.4 Error handling: Deepgram or Groq drops, session cleanup on disconnect
- [ ] 5.5 Tests for the session state machine (fake STT, TTS and agent)
- [ ] 5.6 Update README (structure, env vars, how to run)

## Later
Eager end-of-turn, tools, memory store, auth, STUN/TURN, multi-session scaling.
