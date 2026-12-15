# VoiceBot API

FastAPI backend for the WebRTC voice agent. Layout mirrors PixPipeline:
`app.py` and `src/{app,config,constant,controller,database,helper,logger,middleware,model,repository,routes,service,utils}`.

- `make install` – install locked dependencies
- `make dev` – run on http://localhost:8000
- `make format` – format and fix with ruff
- `make check` – ruff and mypy

Config comes from `.env` (see `.env.example` and the table in the root README).

## Where things live

| File | Job |
|---|---|
| `controller/webrtc_controller.py` | `POST /webrtc/offer`: builds a session and returns the WebRTC answer |
| `service/voice_session_service.py` | One conversation: connects the four services below and runs the turn loop, barge-in, timings and shutdown |
| `service/webrtc_transport.py` | WebRTC peer: mic audio in, agent audio out, data channel messages |
| `service/outgoing_audio_track.py` | Queue of 20 ms frames played at real-time speed, silence when empty |
| `service/stt_service.py` | Deepgram Flux WebSocket |
| `service/tts_service.py` | Deepgram Aura WebSocket, including `Clear` |
| `service/agent_service.py` | LangGraph graph, Groq streaming, per-session memory, trimming an interrupted answer |
| `utils/audio.py` | Resampling and cutting audio into frames |
| `utils/sentence_chunker.py` | Groups tokens into sentences for TTS |
| `utils/reply_progress.py` | Works out how much of an answer was actually played |
| `utils/turn_timings.py` | Stopwatch for the latency numbers |
| `model/voice_event.py` | Messages sent to the browser |

Sessions are removed when the browser disconnects, when Flux or Aura drops, and at server shutdown.
Latency per turn is logged as `Turn timings ...` and sent to the browser as a `timings` event.
