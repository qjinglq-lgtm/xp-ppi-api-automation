from __future__ import annotations

from datetime import datetime
from pathlib import Path


def build_report_dir(project_root: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = project_root / "reports" / timestamp
    report_dir.mkdir(parents=True, exist_ok=True)
    return report_dir
