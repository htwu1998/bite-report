from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "scoring.yml"
SEEDS = ROOT / "dbt" / "seeds"
RAW = ROOT / "data" / "raw"
BUILD = ROOT / "build"
DB = BUILD / "bite_report.duckdb"
SITE = ROOT / "site"
