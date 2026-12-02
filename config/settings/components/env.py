"""The single ``environ.Env`` instance, with ``.env`` loaded when the file exists."""

import os
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent

env = environ.Env()
# Real environment variables win over the file. Production hosts normally inject
# variables through systemd's EnvironmentFile and have no .env at all. ENV_FILE
# points elsewhere (the settings tests use it to ignore a developer's .env).
env.read_env(os.environ.get("ENV_FILE", BASE_DIR / ".env"), overwrite=False)
