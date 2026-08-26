"""Configuration de l'application, pilotée par variables d'environnement.

Toutes les valeurs ont un défaut raisonnable pour un lancement local ; en
conteneur Docker, CACHE_DIR est monté en volume pour persister le cache.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

CACHE_DIR = Path(os.environ.get("CACHE_DIR", "./cache")).resolve()
HISTORY_START_YEAR = int(os.environ.get("HISTORY_START_YEAR", "1940"))
CACHE_COORD_PRECISION = int(os.environ.get("CACHE_COORD_PRECISION", "2"))
ARCHIVE_LAG_DAYS = int(os.environ.get("ARCHIVE_LAG_DAYS", "6"))
MIN_DAYS_HISTORICAL = int(os.environ.get("MIN_DAYS_HISTORICAL", "4"))
MIN_WEEK_COVERAGE = float(os.environ.get("MIN_WEEK_COVERAGE", "0.9"))

DASH_HOST = os.environ.get("DASH_HOST", "0.0.0.0")
DASH_PORT = int(os.environ.get("DASH_PORT", "8050"))
DASH_DEBUG = os.environ.get("DASH_DEBUG", "false").lower() == "true"

CACHE_DIR.mkdir(parents=True, exist_ok=True)
