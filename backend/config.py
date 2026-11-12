"""Loads the portal's settings from config.yaml in the repo root."""

import json
import os
from pathlib import Path

import yaml

# Find config.yaml relative to this file, so it works no matter
# which folder the server is started from.
# Optional override MLOPS_CONFIG: used on Cloud Run, where the secret is mounted in its own folder; unset everywhere else.
CONFIG_PATH = Path(os.environ.get("MLOPS_CONFIG", Path(__file__).parent.parent / "config.yaml"))

# Sample data returned instead of real GCP data when use_mock_data is true.
MOCK_DATA_PATH = Path(__file__).parent / "mock_data.json"


def load_config():
    """Read config.yaml and return its settings as a dict."""
    if not CONFIG_PATH.exists():
        # Fail early with a helpful message instead of a confusing error later.
        raise FileNotFoundError(
            "config.yaml not found - copy config.example.yaml to config.yaml "
            "and fill in your values"
        )
    with open(CONFIG_PATH) as config_file:
        return yaml.safe_load(config_file)


def load_mock_data(section):
    """Return one section of mock_data.json, e.g. load_mock_data("pipelines")."""
    # Lives here, next to the settings, because every module (2-6) will reuse it.
    with open(MOCK_DATA_PATH) as mock_file:
        return json.load(mock_file)[section]


# Load once at startup; other files use: from config import settings
settings = load_config()


def runs_database_path():
    """Where the local run database file lives (Part 9b); a relative path counts from the repo root."""
    # .get with a default, so an older config.yaml without the key still works.
    return Path(__file__).parent.parent / settings.get("runs_database", "runs.db")
