"""Central filesystem paths for the installed SIE source package."""

from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
SRC_DIR = PACKAGE_DIR.parent
PROJECT_ROOT = SRC_DIR.parent
DATA_DIR = PROJECT_ROOT / "data"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
SOURCE_CATALOG_PATH = DATA_DIR / "source_catalog.json"
ENV_FILE = PROJECT_ROOT / ".env"
