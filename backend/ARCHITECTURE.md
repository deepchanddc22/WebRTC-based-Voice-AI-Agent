# How the VoiceBot backend works

This page explains the backend in plain language. Read it top to bottom once, then use the
"Where do I change X?" table when you come back later.

## 1. The big picture

A person talks into the browser. The backend listens, thinks, and talks back. Four outside
systems do the heavy work, and one Python class (`VoiceSessionService`) connects them.

```
 Browser  ──mic audio (WebRTC)──▶  Backend  ──audio──▶  Deepgram Flux    (speech to text)
    ▲                                 │  ◀──text───────
    │                                 │
    │                                 ├──text──▶  Groq LLM via LangGraph  (thinks of a reply)
    │                                 │  ◀──words─
    │                                 │
    │                                 ├──text──▶  Deepgram Aura           (text to speech)
    └──────reply audio (WebRTC)───────┘  ◀──audio──
                                      │
                                      ├──chat memory──▶  Redis     (what the bot remembers)
                                      ├──lookups──────▶  Pinecone  (knowledge base)
                                      └──history──────▶  Postgres  (permanent record)
```

One browser connection is one **session**. Each session gets its own Flux connection, its own
Aura connection and its own agent. Nothing is shared between sessions except Redis and Postgres.

## 2. What happens during one conversation turn

Follow the numbers. File names are in brackets.

1. **You speak.** The browser sends mic audio over WebRTC. [`webrtc_transport.py`] receives it and
   converts it to 16 kHz audio, which is what Flux wants.
2. **Flux transcribes.** [`stt_service.py`] streams the audio to Flux. Flux sends back partial
   transcripts while you talk, and an `EndOfTurn` message when it decides you are done.
3. **The session reacts.** [`voice_session_service.py`] sees `EndOfTurn` in `forward_transcripts`
   and calls `start_reply(text)`.
4. **Your words are saved.** `run_reply` writes your message to Postgres.
5. **The agent thinks.** [`agent_service.py`] reads the recent conversation from Redis, adds your
   words, and runs the LangGraph graph. The graph sends everything to Groq and streams the
   answer back word by word.
6. **Words become sentences.** [`sentence_chunker.py`] groups the words into whole sentences, so
   the voice does not speak half a thought.
7. **Sentences become audio.** [`tts_service.py`] sends each sentence to Aura and gets speech
   back. The session resamples it to 48 kHz and queues it in [`outgoing_audio_track.py`].
8. **You hear it.** The outgoing track plays the queue to the browser in real time. When the
   queue is empty it plays silence.
9. **The answer is saved.** After the last sentence the full answer is written to Postgres.

Between steps 5 and 8 the browser also receives small JSON messages on the data channel
(`transcript`, `reply`, `state`, `interrupt`, `timings`, `error`). They are defined in
[`voice_event.py`].

## 3. Talking over the bot (interruptions)

If you say 3 or more words while the bot is thinking or speaking, the session calls `interrupt()`.
In order, it:

1. works out how much audio you actually heard (`played_seconds`),
2. turns that into the text you actually heard (`ReplyProgress.spoken_text`),
3. cancels the running reply,
4. empties the audio queue and tells Aura to forget what is left (`Clear`),
5. stores only the heard words as the agent's reply in Redis, never the unheard rest,
6. saves those heard words to Postgres,
7. tells the browser with an `interrupt` event.

The reason for steps 1 to 2: the bot should not "remember" saying things you never heard.

## 4. Where data lives

| Store | What is in it | Who writes it | How long it lives |
|---|---|---|---|
| **Redis (Upstash)** | One list per session, key `voicebot:chat:<session_id>`. Each entry is a line of JSON like `{"role":"user","text":"hi"}`. Only the newest `MAX_CONTEXT_MESSAGES` are kept. | `ChatMemoryRepository`, called by the agent | Expires `MEMORY_TTL_MINUTES` after the last message |
| **Pinecone** | One record per piece of knowledge: dense vector, sparse vector and the text. | `KnowledgeRepository`, through the ingest endpoints | Until you delete the source |
| **Postgres (Neon)** | Tables `conversations` and `messages`: the readable record | `HistoryRepository`, called by the session | Forever |
| **Memory** | Live objects: sockets, audio queues, running tasks | The session | Until the session ends |

The two stores do not talk to each other. The agent only ever reads Redis. The permanent record
only ever goes to Postgres. You can open any `voicebot:chat:*` key in the Upstash data browser and
read the conversation as plain text. If you lose Redis, running conversations lose their memory but your
history is safe. If you lose Postgres, you lose the record but conversations keep working
(failed history writes are logged, not raised).

Read history back with `GET /history` and `GET /history/{session_id}`.

## 5. Looking things up (knowledge base)

The bot does not search on every turn. That would add delay and invite wrong answers. Instead
the language model is given one tool, `search_knowledge_base`, and the system prompt tells it to
use the tool only for specific facts: policies, prices, product details, opening hours,
procedures. Greetings, thanks, small talk and general knowledge never trigger a lookup.

When the model does decide to look something up:

1. It says a very short phrase such as "One moment", then calls the tool with a short keyword query.
2. [`knowledge_service.py`] turns the query into two vectors on this machine: a dense one (meaning)
   and a sparse one (exact words, BM25 style). This takes about ten milliseconds.
3. [`knowledge_repository.py`] sends both to Pinecone in one query. Pinecone scores every stored
   passage as `0.7 x meaning + 0.3 x words` and returns the best few. That mix is the "hybrid" part.
4. The passages come back with their stored dense vectors. The service recomputes the plain
   cosine similarity for each one and drops anything below `RAG_MIN_SIMILARITY`, or far below the
   best match. If nothing is left, the tool answers "nothing relevant", and the bot says it does
   not have that information instead of guessing.
5. The model reads the passages and answers in one to three sentences.

Only the final spoken answer is saved to memory and history, never the passages.

**Putting knowledge in.** Send plain text to the API. A source is a name you choose. Sending the
same source again replaces it.

```bash
curl -X POST localhost:8000/knowledge -H 'content-type: application/json' \
  -d '{"source": "refund-policy", "text": "Refunds are paid within five business days..."}'
curl localhost:8000/knowledge
curl -X DELETE localhost:8000/knowledge/refund-policy
```

The text is cut into pieces of at most 700 characters, split at paragraphs and sentences. Each piece
is one Pinecone record with id `<source>#<position>`, so a source's records can be found by prefix.
These endpoints have no login. Do not expose the backend publicly until you add one.

## 6. Start-up and shut-down

[`application.py`] controls this in `lifespan`.

Start-up: open Redis, open Postgres, create the two tables if missing, then accept requests.
If Redis or Postgres is down, the app refuses to start.

A session starts when the browser calls `POST /webrtc/offer` ([`webrtc_controller.py`]). The
controller creates the agent and the session, and returns the WebRTC answer.

A session stops when the browser disconnects, when Flux or Aura drops, or at server shutdown.
`stop()` cancels its tasks, closes WebRTC, Flux and Aura, and marks the conversation as ended.

## 7. Where do I change X?

| I want to... | Change this |
|---|---|
| Change how the bot behaves or sounds in text, or when it looks things up | [`constant/agent_prompt.py`] |
| Add or change what the bot knows | `POST /knowledge` (see section 5) |
| Make lookups stricter or looser | `RAG_MIN_SIMILARITY` and `RAG_TOP_K` in `.env` |
| Change the keyword versus meaning mix | `HYBRID_ALPHA` in [`constant/knowledge.py`] |
| Change the LLM model or temperature | `GROQ_MODEL` in `.env`, or [`helper/chat_model.py`] |
| Change the voice | `model` default in [`tts_service.py`] |
| Make the bot easier or harder to interrupt | `INTERRUPT_MIN_WORDS` in `.env` |
| Make it wait longer before answering | `EOT_THRESHOLD` and `EOT_TIMEOUT_MS` in `.env` |
| Add an event the browser can receive | [`model/voice_event.py`], then send it with `session.notify(...)` |
| Store another thing per message | [`model/history_table.py`] and [`repository/history_repository.py`] |
| Add a new endpoint | New file in `controller/`, register it in [`routes/register_route.py`] |
| Change how long the bot remembers | `MEMORY_TTL_MINUTES` and `MAX_CONTEXT_MESSAGES` in `.env` |
| Change how memory is stored in Redis | [`repository/chat_memory_repository.py`] |

## 8. Words that confuse people

- **Session**: one browser connection, one conversation. Not a login session.
- **Chat memory**: the recent messages the bot is shown on every turn. Stored in Redis so it is
  fast, and trimmed so it never grows without limit.
- **History**: the permanent record in Postgres. The bot never reads it.
- **Flux / Aura**: Deepgram's speech to text and text to speech.
- **RAG**: letting the bot look up facts in your own documents before it answers.
- **Hybrid search**: matching on meaning (dense vectors) and on exact words (sparse vectors) together.
- **Barge-in**: talking over the bot. Same thing as an interruption.
- **Data channel**: a side connection inside WebRTC for small JSON messages (not audio).

## 9. Things that are hard to maintain today, and how to fix them

These are suggestions, not changes already made. They are ordered by how much they would help.

### 9.1 `VoiceSessionService` does too many jobs

It is about 250 lines and handles transcripts, running the reply, playing audio, interruption,
timings, history and shutdown. To understand one of these you must read all of them.

Suggested split. The session stays as a thin coordinator:

```python
class ReplyPlayer:
    async def play(self, sentences: AsyncIterator[str]) -> None: ...
    async def interrupt(self) -> str: ...

class ConversationRecorder:
    async def start(self) -> None: ...
    async def save_message(self, role: Role, text: str) -> None: ...
    async def end(self) -> None: ...

class VoiceSessionService:
    def __init__(self, stt, agent, player, recorder, ...): ...
```

`ReplyPlayer` would own `play`, `play_audio`, `ReplyProgress` and the TTS connection.
Then "how does audio get out" lives in one file.

### 9.2 The `record(...)` helper is awkward

Today: `await self.record(self.history.add_message(...))`. Passing a coroutine into a wrapper
is hard to read and can warn "coroutine was never awaited" if the call is cancelled.

The `ConversationRecorder` above fixes it. Each method catches and logs errors itself:

```python
class ConversationRecorder:
    async def save_message(self, role: Role, text: str) -> None:
        try:
            await self.history.add_message(self.session_id, role, text)
        except Exception:
            logger.exception("Could not save the %s message", role)
```

### 9.3 The controller builds everything by hand

`accept_offer` creates the model, agent, Flux client, Aura client and session inline. Move that
into one factory, so the controller only parses the request and returns the answer:

```python
session = session_factory.create()
answer = await session.start(offer.sdp, offer.type)
```

### 9.4 `app.state` has no types

`request.app.state.history` is typed as "anything", so a typo is only found at runtime. Use
FastAPI dependencies, as the FastAPI docs show for `SettingsDep`:

```python
def get_history(request: Request) -> HistoryRepository:
    return request.app.state.history


HistoryDep = Annotated[HistoryRepository, Depends(get_history)]
```

Then a route says `history: HistoryDep` and the type checker can help.

### 9.5 There are no tests

All test files were removed earlier. The cheapest ones to bring back, because they need no
network, are `ReplyProgress` (what was heard), `SentenceChunker` (where sentences end) and the
audio resampler. Those are the pieces most likely to break silently.

### 9.6 Smaller things

- The audio constants (`16000`, `24000`, `48000`) are spread over three files. One
  `constant/audio.py` would give them a single home.
- Event names such as `"EndOfTurn"` and `"TurnInfo"` are plain strings. Constants or an enum
  would stop typos.
- `stop()` in the session runs several awaits in a row. If one raises, the rest are skipped.
  Wrapping each in its own try block, or using an `AsyncExitStack`, makes shutdown reliable.
