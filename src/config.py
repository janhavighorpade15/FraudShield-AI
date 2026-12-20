"""Versioned defaults. Units: transaction amounts in demo currency units; time in hours."""
from pathlib import Path
import os
from dataclasses import dataclass

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.getenv("FRAUDSHIELD_MODEL", str(ROOT / "models" / "demo_bundle.joblib")))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "data" / "investigations.db"))
SEED = 42

@dataclass(frozen=True)
class Settings:
    small_amount: float = 100.0
    use_balance: bool = True
    short_hours: float = 1.0
    medium_hours: float = 6.0
    long_hours: float = 24.0
    investigation_cost: float = 15.0
    missed_fraction: float = 1.0
    moderate: float = 30.0
    high: float = 60.0
    critical: float = 80.0

    def __post_init__(self):
        if not 0 <= self.moderate < self.high < self.critical <= 100:
            raise ValueError("Risk bands must be ordered")
        if self.small_amount <= 0 or not 0 < self.short_hours < self.medium_hours < self.long_hours:
            raise ValueError("Invalid amount or rolling windows")
        if self.investigation_cost < 0 or not 0 <= self.missed_fraction <= 1:
            raise ValueError("Invalid cost assumptions")
