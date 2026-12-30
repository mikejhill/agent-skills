"""Write the nightly export."""
from datetime import date
from pathlib import Path

TARGET = Path("/mnt/exports/out")


def main(rows):
    (TARGET / f"{date.today()}.csv").write_text("\n".join(rows), encoding="utf-8")
