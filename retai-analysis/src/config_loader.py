import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict


def load_config(config_path: str = "config.json") -> Dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with path.open("r", encoding="utf-8") as f:
        config = json.load(f)

    # Pre-parse start_date and end_date into datetime objects for fast comparison
    date_fmt = "%Y-%m-%d"
    start_str = config["filter"]["start_date"]
    end_str = config["filter"]["end_date"]

    config["filter"]["start_dt"] = datetime.strptime(start_str, date_fmt)
    # Set end_date to the end of the day (23:59:59) to include all transactions on the final day
    end_dt = datetime.strptime(end_str, date_fmt)
    config["filter"]["end_dt"] = end_dt.replace(hour=23, minute=59, second=59)

    return config
