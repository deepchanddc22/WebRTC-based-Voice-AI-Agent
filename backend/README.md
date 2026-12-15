# VoiceBot API

FastAPI backend for the WebRTC voice agent. Layout mirrors PixPipeline:
`app.py` and `src/{app,config,constant,controller,database,helper,logger,middleware,model,repository,routes,service,utils}`.

- `make install` – install locked dependencies
- `make dev` – run on http://localhost:8000
- `make check` – ruff and mypy

Config comes from `.env` (see `.env.example`).
