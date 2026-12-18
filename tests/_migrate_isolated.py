"""Apply existing migrations to saffocare_pytest_isolated. Not a test."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

raw = os.environ.get("DATABASE_URL", "")
if not raw:
    for line in Path(".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("DATABASE_URL="):
            raw = line.split("=", 1)[1].strip()
            break
os.environ["DATABASE_URL"] = raw.rsplit("/", 1)[0] + "/saffocare_pytest_isolated"

from config import settings
print("target", settings.DATABASE_URL.rsplit("/", 1)[-1].split("?")[0])
from alembic.config import Config
from alembic import command

cfg = Config("alembic.ini")
command.upgrade(cfg, "head")
print("migrated", "saffocare_pytest_isolated")
