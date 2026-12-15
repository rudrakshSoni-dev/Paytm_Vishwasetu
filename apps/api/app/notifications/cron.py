import hmac

from fastapi import HTTPException, status


def verify_cron_secret(provided: str | None, expected: str) -> None:
    """Constant-time check of the X-Cron-Secret header used by the Render cron job."""
    if (
        not provided
        or not expected
        or not hmac.compare_digest(provided.encode(), expected.encode())
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid cron secret")
