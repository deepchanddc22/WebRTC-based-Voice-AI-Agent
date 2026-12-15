import time


class TurnTimings:
    def __init__(self) -> None:
        self.started_at = time.perf_counter()
        self.marks: dict[str, int] = {}
        self.reported = False

    def mark(self, name: str) -> None:
        if name not in self.marks:
            self.marks[name] = round((time.perf_counter() - self.started_at) * 1000)

    def get(self, name: str) -> int | None:
        return self.marks.get(name)
