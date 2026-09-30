"""JagaRupa azd hooks (feature 002): preflight, post-provision steps and shared helpers."""

from pathlib import Path

INFRA_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = INFRA_DIR.parent
CONTRACTS_DIR = INFRA_DIR / "contracts"
DATA_DIR = INFRA_DIR / "data"

SUBSCRIPTION_ID = "c0f8e8db-df85-4636-89a4-6f7f749a9791"
RESOURCE_GROUP = "RG-RnD-JagaRupa"
