"""Application settings for HydroSense Stage 3."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
STANDARDS_DATA_PATH = Path(__file__).resolve().parent / "standards_data.json"


@dataclass(frozen=True)
class Settings:
    """Immutable runtime settings for Stage 3."""

    app_name: str = "HydroSense Stage 3 - AI Advisory & Remediation API"
    app_version: str = "1.0.0"


settings = Settings()
