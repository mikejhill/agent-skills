"""Run the coordinator helper from source on Windows, Linux, or macOS."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from coordinator.cli import main

sys.exit(main())
