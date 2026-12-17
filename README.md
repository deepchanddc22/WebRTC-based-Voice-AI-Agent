# WebRTC VoiceBot

A low-latency, interruptible voice agent for the browser.

```
Browser mic ⇄ WebRTC ⇄ FastAPI session ⇄ Deepgram Flux (speech to text)
                                       ⇄ LangGraph + Groq (the answer)
                                       ⇄ Deepgram Aura (text to speech)
```

The browser only talks to this backend. The Deepgram and Groq keys never leave the server.

## Run it

Needs a Deepgram key and a Groq key in `backend/.env` (copy `backend/.env.example`).

```bash
# terminal 1
cd backend
make install
make dev            # http://localhost:8000

# terminal 2
cd frontend
npm install
npm run dev         # http://localhost:3000
```

Open http://localhost:3000, click **Start conversation**, allow the microphone and talk. Use headphones, or the agent hears itself. Talk over the agent to interrupt it.

## Environment variables (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `DEEPGRAM_API_KEY` | none, required | Flux speech to text and Aura text to speech |
| `GROQ_API_KEY` | none, required | The language model |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model name |
| `EOT_THRESHOLD` | `0.6` | How sure Flux must be that you finished talking. Lower is faster but may cut you off in a pause. Range 0.5 to 0.9. |
| `EOT_TIMEOUT_MS` | `5000` | Longest silence before Flux ends the turn anyway |
| `INTERRUPT_MIN_WORDS` | `3` | Words you must say over the agent before it stops. Shorter sounds are ignored. |
| `CORS_ALLOWED_ORIGINS` | `["http://localhost:3000"]` | Allowed browser origins |
| `REDIS_URL` | none, required | Upstash connection string (`rediss://default:<password>@<name>.upstash.io:6379`). Holds the recent conversation the bot remembers. |
| `DATABASE_URL` | none, required | Neon connection string as copied from the Neon console (`postgresql://...?sslmode=require`). Holds conversation history. |
| `PINECONE_API_KEY` | none, required | Pinecone API key. The index is created on first start (serverless, AWS us-east-1, the free region). |
| `PINECONE_INDEX_NAME` | `voicebot-knowledge` | Name of the knowledge index |
| `PINECONE_INDEX_HOST` | empty | The index's host address from the Pinecone dashboard. When set, the app connects straight to the index and skips Pinecone's index lookup at start-up, which makes start-up independent of Pinecone's control API. |
| `RAG_TOP_K` | `3` | Most passages fetched per lookup |
| `RAG_MIN_SIMILARITY` | `0.55` | How close a passage must be to count. Raise it if the bot answers from unrelated text. Lower it if it says it does not know too often. |
| `MEMORY_TTL_MINUTES` | `1440` | How long an idle conversation stays in Redis |
| `MAX_CONTEXT_MESSAGES` | `40` | Most recent messages kept per conversation and sent to the model |
| `PORT` | `8000` | Backend port |

`frontend` reads `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).

## How a turn works

1. The browser sends mic audio over WebRTC. The backend resamples it to 16 kHz and streams it to Flux.
2. Flux sends live transcripts. When it reports `EndOfTurn`, the session starts a reply.
3. LangGraph runs Groq and streams tokens. They are grouped into sentences.
4. Each sentence goes to Aura and is flushed. The audio comes back in chunks, is resampled to 48 kHz, cut into 20 ms frames and queued on the outgoing WebRTC track.
5. If you say at least `INTERRUPT_MIN_WORDS` words (default 3) while the agent is thinking or speaking, the session cancels the reply, clears Aura and the audio queue, trims the saved answer to the words that were actually played, and sends `interrupt` to the browser.

The data channel named `events` carries small JSON messages to the browser:

| `type` | Meaning |
|---|---|
| `transcript` | What you said, partial or final |
| `reply` | A sentence the agent is about to say |
| `state` | `listening`, `thinking` or `speaking` |
| `interrupt` | The agent was cut off. `spoken_text` is what was heard. |
| `timings` | Milliseconds after you stopped: model first word, voice ready, audio sent |
| `error` | Something failed. The text is safe to show. |

## Layout

- `backend/` FastAPI. Layout mirrors PixPipeline: `app.py` and `src/{app,config,constant,controller,database,helper,logger,middleware,model,repository,routes,service,utils}`. See `backend/README.md`.
- `frontend/` Next.js with Redux (Rematch). `src/lib/webrtc` holds the browser client, `src/store` the Redux store, `src/components` the UI.

## Not built yet

Eager end-of-turn, tools, a persistent memory store, auth, STUN and TURN servers, and running more than one server instance. Tests were removed on purpose.
