"""Lance le serveur : ``python -m subtitler``."""

import logging
import os
from pathlib import Path

import uvicorn

from subtitler.api import create_app
from subtitler.config import load_env_file

# Projet/.env, le même fichier que celui lu par Docker Compose.
ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def main() -> None:
    load_env_file(ENV_FILE)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(
        create_app(),
        host=os.environ.get("SUBTITLER_HOST", "127.0.0.1"),
        port=int(os.environ.get("SUBTITLER_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
