from app.core.rate_limit import FixedWindowRateLimiter


class FakeClock:
    def __init__(self, now: float = 0.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_blocks() -> None:
    limiter = FixedWindowRateLimiter(clock=FakeClock())

    results = [limiter.hit("1.2.3.4", limit=5) for _ in range(6)]

    assert results == [True] * 5 + [False]


def test_keys_are_counted_separately() -> None:
    limiter = FixedWindowRateLimiter(clock=FakeClock())
    for _ in range(5):
        limiter.hit("a", limit=5)

    assert limiter.hit("b", limit=5)
    assert not limiter.hit("a", limit=5)


def test_new_window_starts_fresh() -> None:
    clock = FakeClock(10.0)
    limiter = FixedWindowRateLimiter(clock=clock)
    for _ in range(6):
        limiter.hit("a", limit=5)

    clock.now = 60.0

    assert limiter.hit("a", limit=5)


def test_seconds_until_reset() -> None:
    clock = FakeClock(125.5)
    limiter = FixedWindowRateLimiter(clock=clock)

    assert limiter.seconds_until_reset() == 55
    clock.now = 179.99
    assert limiter.seconds_until_reset() == 1


def test_reset_forgets_counts() -> None:
    limiter = FixedWindowRateLimiter(clock=FakeClock())
    for _ in range(6):
        limiter.hit("a", limit=5)

    limiter.reset()

    assert limiter.hit("a", limit=5)
