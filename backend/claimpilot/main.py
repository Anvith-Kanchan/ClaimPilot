"""Development & production WSGI entrypoint for ClaimPilot."""

from __future__ import annotations

from werkzeug.serving import run_simple

from claimpilot.api.http_app import create_app
from claimpilot.config import Settings

app = create_app()


def run() -> None:
    settings = Settings()
    run_simple(
        hostname=settings.host,
        port=settings.port,
        application=create_app(settings),
        use_reloader=settings.env == "development",
        threaded=True,
    )


if __name__ == "__main__":
    run()
