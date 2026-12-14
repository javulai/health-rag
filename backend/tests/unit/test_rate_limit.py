from concurrent.futures import ThreadPoolExecutor

import pytest

from app.core.rate_limit import SlidingWindowLimiter


def test_keys_are_independent_and_window_expires_without_rejected_attempt_extending_it():
    now = [100.0]
    limit = SlidingWindowLimiter(limit=2, window=60, clock=lambda: now[0])
    assert limit.retry_after("alice") == 0
    now[0] = 110
    assert limit.retry_after("alice") == 0
    now[0] = 130
    assert limit.retry_after("alice") == 30
    assert limit.retry_after("bob") == 0
    now[0] = 160
    assert limit.retry_after("alice") == 0
    assert limit.retry_after("alice") == 10


def test_concurrent_attempts_cannot_exceed_quota():
    limit = SlidingWindowLimiter(limit=10, clock=lambda: 100)
    with ThreadPoolExecutor(max_workers=16) as pool:
        values = list(pool.map(lambda _: limit.retry_after("same-account"), range(100)))
    assert values.count(0) == 10
    assert values.count(60) == 90


def test_capacity_does_not_evict_live_keys_and_recovers_after_expiry():
    now = [0.0]
    limit = SlidingWindowLimiter(limit=1, max_keys=2, clock=lambda: now[0])
    assert limit.retry_after("a") == limit.retry_after("b") == 0
    assert limit.retry_after("c") == 60
    assert limit.retry_after("a") == 60
    now[0] = 60
    assert limit.retry_after("c") == 0


@pytest.mark.parametrize("kwargs", [{"limit": 0}, {"window": 0}, {"max_keys": 0}])
def test_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        SlidingWindowLimiter(**kwargs)
