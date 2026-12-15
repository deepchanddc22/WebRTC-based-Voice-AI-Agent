from src.model.voice_event import InterruptEvent, ReplyEvent, StateEvent, TranscriptEvent


def test_transcript_event_json() -> None:
    event = TranscriptEvent(text="hello", is_final=True)

    assert event.model_dump_json() == '{"type":"transcript","text":"hello","is_final":true}'


def test_state_event_json() -> None:
    assert StateEvent(state="thinking").model_dump_json() == '{"type":"state","state":"thinking"}'


def test_interrupt_event_json() -> None:
    assert InterruptEvent().model_dump_json() == '{"type":"interrupt"}'


def test_reply_event_json() -> None:
    assert ReplyEvent(text="Hi there").model_dump_json() == '{"type":"reply","text":"Hi there"}'
