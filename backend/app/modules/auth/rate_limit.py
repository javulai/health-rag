"""Per-identity authentication quotas; no trusted-proxy/IP assumption."""

import hashlib

from fastapi import HTTPException

from app.core.rate_limit import SlidingWindowLimiter

limiter = SlidingWindowLimiter()


def throttle(operation: str, identity: str):
    # Do not retain raw usernames, nonce values or Google subject identifiers in memory keys.
    key = hashlib.sha256(f"{operation}\0{identity}".encode()).hexdigest()
    seconds = limiter.retry_after(key)
    if seconds:
        raise HTTPException(
            429,
            "Энэ нэвтрэх оролдлогын хязгаарт хүрлээ. Түр хүлээгээд дахин оролдоно уу.",
            headers={"Retry-After": str(seconds)},
        )
