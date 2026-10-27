"""Loads the portal's settings from config.yaml in the repo root."""

from pathlib import Path

import yaml

# Find config.yaml relative to this file, so it works no matter
# which folder the server is started from.
CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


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


# Load once at startup; other files use: from config import settings
settings = load_config()
