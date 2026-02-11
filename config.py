"""Lädt config.yaml und .env."""
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


def load_config():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Konfiguration fehlt: {CONFIG_PATH}\n"
            "Kopiere config.example.yaml nach config.yaml und passe an."
        )
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)
