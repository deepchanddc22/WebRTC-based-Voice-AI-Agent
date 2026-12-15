import logging

NOISY_LOGGERS = ("aioice", "aiortc", "websockets", "httpx", "httpcore", "groq")


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    for name in NOISY_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
