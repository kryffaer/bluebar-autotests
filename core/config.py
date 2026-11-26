from dataclasses import dataclass, field
from os import environ


@dataclass(frozen=True)
class Config:
    url: str
    browser: str
    timeout: int
    headed: bool
    slow_mo_ms: int
    email: str = field(repr=False)
    password: str = field(repr=False)

    @classmethod
    def load(cls):
        slow_mo_ms = int(environ.get("SLOW_MO_MS", "0"))
        if slow_mo_ms < 0:
            raise ValueError("SLOW_MO_MS must be non-negative")
        return cls(
            environ.get("BASE_URL", "https://bluebarindustries.com.au").rstrip("/"),
            environ.get("BROWSER", "chromium"),
            int(environ.get("TIMEOUT_MS", "15000")),
            environ.get("HEADED", "false").lower() == "true",
            slow_mo_ms,
            environ.get("TEST_EMAIL", ""),
            environ.get("TEST_PASSWORD", ""),
        )


