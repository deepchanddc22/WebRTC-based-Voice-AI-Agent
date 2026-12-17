class ReplyProgress:
    def __init__(self, sample_rate: int) -> None:
        self.bytes_per_second = sample_rate * 2
        self.sentences: list[str] = []
        self.sentence_ends: list[float] = []
        self.pushed_seconds = 0.0

    def add_sentence(self, text: str) -> None:
        self.sentences.append(text)

    def add_audio(self, size: int) -> None:
        self.pushed_seconds += size / self.bytes_per_second

    def end_sentence(self) -> None:
        self.sentence_ends.append(self.pushed_seconds)

    def spoken_text(self, played_seconds: float) -> str:
        spoken: list[str] = []
        start = 0.0
        for index, sentence in enumerate(self.sentences):
            end = (
                self.sentence_ends[index]
                if index < len(self.sentence_ends)
                else self.pushed_seconds
            )
            if played_seconds >= end and end > start:
                spoken.append(sentence)
            elif played_seconds > start and end > start:
                spoken.append(cut_at_word(sentence, (played_seconds - start) / (end - start)))
                break
            else:
                break
            start = end

        return " ".join(part for part in spoken if part)


def cut_at_word(sentence: str, fraction: float) -> str:
    limit = int(len(sentence) * fraction)
    if limit >= len(sentence):
        return sentence
    cut = sentence.rfind(" ", 0, limit + 1)

    return sentence[:cut].rstrip() if cut > 0 else ""
