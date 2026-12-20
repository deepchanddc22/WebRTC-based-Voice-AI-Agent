# VoiceBot API

FastAPI backend for the WebRTC voice agent. Layout mirrors PixPipeline:
`app.py` and `src/{app,config,constant,controller,database,helper,logger,middleware,model,repository,routes,service,utils}`.

- `make install` – install locked dependencies
- `make dev` – run on http://localhost:8000 (needs `REDIS_URL` and `DATABASE_URL` in `.env`)
- `make format` – format and fix with ruff
- `make check` – ruff and mypy

New here? Read [ARCHITECTURE.md](ARCHITECTURE.md) first: how a turn works, where data lives, where to change things.

Config comes from `.env` (see `.env.example` and the table in the root README).

## Where things live

| File | Job |
|---|---|
| `controller/webrtc_controller.py` | `POST /webrtc/offer`: builds a session and returns the WebRTC answer |
| `service/voice_session_service.py` | One conversation: connects the four services below and runs the turn loop, barge-in, timings and shutdown |
| `service/turn_service.py` | Gets short-lived TURN credentials from Cloudflare and caches them. Used by `GET /webrtc/ice-servers` and by each session's peer |
| `service/webrtc_transport.py` | WebRTC peer: mic audio in, agent audio out, data channel messages |
| `service/outgoing_audio_track.py` | Queue of 20 ms frames played at real-time speed, silence when empty |
| `service/stt_service.py` | Deepgram Flux WebSocket |
| `service/tts_service.py` | Deepgram Aura WebSocket, including `Clear` |
| `service/agent_service.py` | LangGraph graph and Groq streaming. Loads the recent conversation from Redis before each turn |
| `repository/chat_memory_repository.py` | Conversation memory in Redis (Upstash): one list per session, one readable JSON message per entry, size limit and expiry |
| `service/knowledge_service.py` | Cuts text into pieces, embeds them, and runs a filtered search |
| `repository/knowledge_repository.py` | Hybrid search, replace and delete in Pinecone |
| `helper/embedder.py` | Local embedding models: dense (`bge-small`) and sparse (BM25). Downloaded on first start, about 130 MB |
| `helper/pinecone_index.py` | Opens the Pinecone index. Creates it on first start, unless `PINECONE_INDEX_HOST` is set |
| `controller/knowledge_controller.py` | `POST /knowledge`, `GET /knowledge`, `DELETE /knowledge/{source}` |
| `controller/history_controller.py` | `GET /history` lists conversations, `GET /history/{session_id}` returns its messages |
| `repository/history_repository.py` | Reads and writes conversations and messages in Postgres (Neon) |
| `database/database.py` | Async SQLAlchemy engine, session factory, table creation at startup |
| `model/history_table.py` | `conversations` and `messages` tables |
| `utils/audio.py` | Resampling and cutting audio into frames |
| `utils/sentence_chunker.py` | Groups tokens into sentences for TTS |
| `utils/reply_progress.py` | Works out how much of an answer was actually played |
| `utils/turn_timings.py` | Stopwatch for the latency numbers |
| `model/voice_event.py` | Messages sent to the browser |

Sessions are removed when the browser disconnects, when Flux or Aura drops, and at server shutdown.
Latency per turn is logged as `Turn timings ...` and sent to the browser as a `timings` event.
