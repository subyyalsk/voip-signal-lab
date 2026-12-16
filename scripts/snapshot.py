"""Online SQLite backup or integrity check. Existing snapshots are preserved."""
from pathlib import Path
import argparse
import os
import sqlite3
from contextlib import closing

root = Path(__file__).resolve().parents[1]
data = Path(os.getenv("DATA_DIR", root / "data"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("file", type=Path)
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
if not args.check:
    source = data / "app.sqlite"
    if not source.is_file():
        raise SystemExit("No database yet")
    args.file.parent.mkdir(parents=True, exist_ok=True)
    args.file.touch(exist_ok=False)
    with closing(sqlite3.connect(source)) as live, closing(sqlite3.connect(args.file)) as copy:
        live.backup(copy)
if not args.file.is_file():
    raise SystemExit("Missing snapshot")
with closing(sqlite3.connect(args.file.resolve().as_uri()+"?mode=ro", uri=True)) as db:
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise SystemExit("Integrity check failed")
print("SQLite integrity OK")
