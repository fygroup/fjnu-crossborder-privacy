import time
import pytest
from app.rate_limit import InMemoryRateLimiter


def test_allows_within_limit():
    rl = InMemoryRateLimiter(max_per_window=3, window_seconds=60)
    for _ in range(3):
        assert rl.allow("1.2.3.4") is True


def test_blocks_when_over():
    rl = InMemoryRateLimiter(max_per_window=2, window_seconds=60)
    rl.allow("1.2.3.4")
    rl.allow("1.2.3.4")
    assert rl.allow("1.2.3.4") is False


def test_separate_keys_dont_interfere():
    rl = InMemoryRateLimiter(max_per_window=1, window_seconds=60)
    assert rl.allow("a") is True
    assert rl.allow("b") is True
    assert rl.allow("a") is False


def test_window_resets():
    rl = InMemoryRateLimiter(max_per_window=1, window_seconds=1)
    assert rl.allow("x") is True
    assert rl.allow("x") is False
    time.sleep(1.2)
    assert rl.allow("x") is True
