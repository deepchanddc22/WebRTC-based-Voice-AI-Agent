# WebRTC VoiceBot

Talk to an AI assistant in your browser, out loud, like a phone call. It answers in a natural voice, you can interrupt it mid-sentence, and when you ask about specific facts it looks them up in your own knowledge base before answering.

- **Real-time voice**: your microphone streams over WebRTC. Speech is transcribed live and the answer is spoken back as soon as the first sentence is ready.
- **Interruptible**: start talking over the bot and it stops, and remembers only what you actually heard.
- **Looks things up only when needed**: small talk is answered directly. Questions about specific facts (policies, prices, error codes) trigger a hybrid search over your documents.
- **Remembers the conversation**: recent messages are kept in Redis, and full history is saved in Postgres.
- **Clean web UI**: a live waveform while the bot speaks, and the transcript on the right.

```
Browser mic ⇄ WebRTC ⇄ FastAPI session ⇄ Deepgram Flux  (speech to text)
                                       ⇄ LangGraph + Groq (the answer, with a search tool)
                                       ⇄ Deepgram Aura   (text to speech)
                                       ⇄ Redis / Postgres / Pinecone
```

The browser only talks to this backend. API keys never reach the browser.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS 4, Redux with Rematch |
| Backend | Python 3.12, FastAPI, aiortc (WebRTC), LangGraph |
| Speech to text | Deepgram Flux (turn detection built in) |
| Language model | Groq, default `openai/gpt-oss-120b` |
| Text to speech | Deepgram Aura |
| Chat memory | Upstash Redis |
| History | Neon Postgres |
| Knowledge base | Pinecone (hybrid dense and sparse search), local fastembed models |

## How it works

### One conversation turn

1. **Mic to server.** The browser sends mic audio over WebRTC. The backend resamples it to 16 kHz and streams it to Flux.
2. **End of turn.** Flux sends live partial transcripts and tells the backend when you have finished speaking (`EndOfTurn`). The browser shows your words as you speak.
3. **Think.** The backend loads the recent conversation from Redis and runs a LangGraph agent on Groq. Tokens stream back and are grouped into sentences.
4. **Speak.** Each sentence goes to Aura as soon as it is complete. The audio is resampled to 48 kHz, cut into 20 ms frames and played on the outgoing WebRTC track, so you hear the first sentence while the rest is still being written.
5. **Interrupt.** If you say at least `INTERRUPT_MIN_WORDS` words while the bot is thinking or speaking, the reply is cancelled, queued audio is cleared, the saved answer is trimmed to the words that were actually played, and the browser is told to stop.
6. **Save.** Both messages are written to Redis (memory) and Postgres (history).

### Looking things up (selective RAG)

The model is given one tool, `search_knowledge_base`. The prompt tells it to use the tool only for specific facts, to say a short phrase like "One moment" first, and to search at most once. Greetings and general chat never touch the database.

When the tool runs:

1. The question is embedded two ways, locally: a **dense** vector (`BAAI/bge-small-en-v1.5`, 384 dimensions, for meaning) and a **sparse** BM25 vector (for exact words like error codes).
2. Pinecone scores both together in one index. The dense part is weighted `0.7` and the sparse part `0.3` (`HYBRID_ALPHA`).
3. A relevance gate drops weak matches. A passage must score at least `RAG_MIN_SIMILARITY` and be within a small margin of the best hit, so off-topic questions return nothing rather than noise.
4. The bot answers from what came back, or says it does not know.

### Where data lives

| Store | What | Why |
|---|---|---|
| Redis (Upstash) | Last `MAX_CONTEXT_MESSAGES` messages per conversation, expires after `MEMORY_TTL_MINUTES` | Fast context for the model |
| Postgres (Neon) | `conversations` and `messages` tables | Permanent, readable history |
| Pinecone | Knowledge passages with dense and sparse vectors | Search |

For file-by-file detail see [backend/README.md](backend/README.md) and [backend/ARCHITECTURE.md](backend/ARCHITECTURE.md).

### Events sent to the browser

A WebRTC data channel named `events` carries small JSON messages:

| `type` | Meaning |
|---|---|
| `transcript` | What you said, partial or final |
| `reply` | A sentence the bot is about to say |
| `state` | `listening`, `thinking` or `speaking` |
| `interrupt` | The bot was cut off. `spoken_text` is what was heard. |
| `timings` | Per-turn latency numbers (the UI ignores them) |
| `error` | Something failed. The text is safe to show. |

## Setup

### 1. Requirements

- Python 3.12 or newer, with a conda or virtual environment (the project uses `uv` to install, and plain `python` to run)
- [uv](https://docs.astral.sh/uv/)
- Node.js 20 or newer and npm
- A modern browser with microphone access (Chrome, Edge, Firefox, Safari)

### 2. Create the accounts you need (all have free tiers)

| Service | You need | Where to get it |
|---|---|---|
| Deepgram | API key | console.deepgram.com |
| Groq | API key | console.groq.com |
| Upstash | Redis connection string | upstash.com, create a Redis database, copy the `rediss://` URL from the Details tab |
| Neon | Postgres connection string | neon.tech, create a project, copy the connection string |
| Pinecone | API key | pinecone.io, create a project and copy the API key |

### 3. Configure the backend

```bash
cd backend
cp .env.example .env
```

Open `backend/.env` and fill in the required values below. Never commit this file.

**Required**

| Variable | Meaning |
|---|---|
| `DEEPGRAM_API_KEY` | Flux speech to text and Aura text to speech |
| `GROQ_API_KEY` | The language model |
| `REDIS_URL` | `rediss://default:<password>@<name>.upstash.io:6379`. Use the full-access password, not the read-only one. |
| `DATABASE_URL` | Neon string as copied (`postgresql://...?sslmode=require`) |
| `PINECONE_API_KEY` | Pinecone key. The index `voicebot-knowledge` (serverless, AWS us-east-1, 384 dimensions, dotproduct) is created on first start. |

**Optional**

| Variable | Default | Meaning |
|---|---|---|
| `PINECONE_INDEX_NAME` | `voicebot-knowledge` | Index name |
| `PINECONE_INDEX_HOST` | empty | The index host from the Pinecone dashboard. If set, the app connects straight to the index and skips Pinecone's control-plane lookup at start-up. Set it if start-up fails with a Pinecone `[500] Internal Error`. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model name |
| `CLOUDFLARE_TURN_KEY_ID` | empty | Cloudflare Realtime TURN key id. Together with the token below it turns TURN on. Leave both empty for local development. |
| `CLOUDFLARE_TURN_API_TOKEN` | empty | API token for that TURN key. It stays on the server and is never sent to the browser. |
| `TURN_CREDENTIAL_TTL_SECONDS` | `86400` | Lifetime of the temporary TURN credentials |
| `EOT_THRESHOLD` | `0.6` | How sure Flux must be that you finished talking. Lower is faster but may cut you off in a pause. Range 0.5 to 0.9. |
| `EOT_TIMEOUT_MS` | `5000` | Longest silence before the turn ends anyway |
| `INTERRUPT_MIN_WORDS` | `3` | Words you must say over the bot before it stops |
| `RAG_TOP_K` | `3` | Most passages fetched per lookup |
| `RAG_MIN_SIMILARITY` | `0.55` | Raise it if the bot answers from unrelated text. Lower it if it says "I don't know" too often. |
| `MEMORY_TTL_MINUTES` | `1440` | How long an idle conversation stays in Redis |
| `MAX_CONTEXT_MESSAGES` | `40` | Messages kept per conversation and sent to the model |
| `CORS_ALLOWED_ORIGINS` | `["http://localhost:3000"]` | Allowed browser origins |
| `PORT` | `8000` | Backend port |

### 4. Configure the frontend (optional)

The frontend calls `http://localhost:8000` by default. To point it elsewhere, set `NEXT_PUBLIC_API_URL` (for example in `frontend/.env.local`). Add that origin to the backend's `CORS_ALLOWED_ORIGINS`.

### 5. Install and run

```bash
# terminal 1: backend  (http://localhost:8000)
cd backend
make install
make dev

# terminal 2: frontend (http://localhost:3000)
cd frontend
npm install
npm run dev
```

The first backend start downloads the two embedding models (about 130 MB) and creates the Pinecone index, so it takes a little longer. Later starts are quick.

### 6. Load the sample knowledge

The repo includes a fictional policy document, [knowledge/brightwave-policies.md](knowledge/brightwave-policies.md), so you can try retrieval right away. Each `##` section is one source. Add one with the API (`source` must not contain `#`):

```bash
curl -X POST http://localhost:8000/knowledge \
  -H "Content-Type: application/json" \
  -d '{"source": "returns-and-refunds", "text": "Annual plans can be refunded in full within 30 days..."}'
```

Other endpoints: `GET /knowledge` lists sources, `DELETE /knowledge/{source}` removes one. Posting an existing `source` replaces it. These endpoints have no authentication, so do not expose them publicly as they are.

Browse saved conversations with `GET /history` and `GET /history/{session_id}`.

### 7. Try it

Open http://localhost:3000, click **Start conversation**, allow the microphone and talk. Use headphones, or the bot hears itself.

- Say "Hi, how are you?" and it answers directly, with no search.
- Ask "What's your refund policy?" or "What does error E4021 mean?" and it says a short "one moment", searches, then answers from the documents.
- Talk over it to interrupt.

## TURN for production (optional locally)

Locally the browser and backend connect directly. Once deployed, users behind strict firewalls or mobile networks may need a TURN relay, and so may a backend with no inbound UDP.

1. In the Cloudflare dashboard open Realtime, then TURN, and create a TURN key. Copy the key id and its API token.
2. Set `CLOUDFLARE_TURN_KEY_ID` and `CLOUDFLARE_TURN_API_TOKEN` in `backend/.env` (or your host's environment settings).
3. Restart the backend.

The backend asks Cloudflare for short-lived credentials, caches them and hands them out two ways: `GET /webrtc/ice-servers` for the browser, and directly to the server's own WebRTC peer. If TURN is not configured, or Cloudflare cannot be reached, calls still work with plain STUN and the problem is logged.

## Development

```bash
cd backend && make check     # ruff and mypy
cd backend && make format    # format and fix
cd frontend && npm run lint && npm run build
```

Project layout:

- `backend/`: FastAPI app. `app.py` and `src/{app,config,constant,controller,database,helper,logger,middleware,model,repository,routes,service,utils}`.
- `frontend/`: Next.js app. `src/lib/webrtc` is the browser client, `src/store` the Redux store, `src/components` the UI.
- `knowledge/`: sample documents to ingest.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Backend exits with "Field required" | A required variable is missing from `backend/.env` |
| Redis `NoPermissionError` | Use the full-access `default` password from Upstash, not the read-only token |
| Pinecone `[500] Internal Error` at start-up | Set `PINECONE_INDEX_HOST` to the index host shown in the Pinecone dashboard |
| Calls work locally but fail for some users once deployed | Turn on TURN (see above). Check the backend log for `Could not get TURN credentials` |
| Page loads but the call never connects | Check the backend is running and `NEXT_PUBLIC_API_URL` and `CORS_ALLOWED_ORIGINS` match |
| "Microphone permission was denied" | Allow the mic for the site in your browser. Microphones need `localhost` or HTTPS. |
| The bot cuts you off mid-pause | Raise `EOT_THRESHOLD` |
| The bot hears itself | Use headphones |
| The bot says "I don't know" for things in your documents | Lower `RAG_MIN_SIMILARITY`, or check the source was ingested with `GET /knowledge` |

## Not built yet

Authentication, and running more than one backend instance.
