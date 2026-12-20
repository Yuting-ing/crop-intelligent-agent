"""Local Flask entry point for the M3 API."""

import os

from src.services.api import create_app


def main() -> None:
    app = create_app()
    host = os.environ.get("CROP_AGENT_HOST", "127.0.0.1")
    port = int(os.environ.get("CROP_AGENT_PORT", "8000"))
    app.run(host=host, port=port, debug=False, use_reloader=False, threaded=True)


if __name__ == "__main__":
    main()