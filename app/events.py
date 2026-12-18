import csv
import threading
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

TABLES = {
    "exposures": ["event_id", "event_time", "experiment", "variant", "visitor_id"],
    "conversions": ["event_id", "event_time", "visitor_id", "event_name"],
}

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def utc_now() -> datetime:
    return datetime.now(UTC)


class EventWriter:
    def __init__(self, events_dir: Path, now: Callable[[], datetime] = utc_now):
        self.events_dir = events_dir
        self.now = now
        self._lock = threading.Lock()
        self._buffer: dict[str, list[dict]] = {table: [] for table in TABLES}

    def add(self, table: str, row: dict) -> None:
        if table not in TABLES:
            raise ValueError(f"unknown table: {table}")
        row = dict(row)
        row.setdefault("event_id", str(uuid.uuid4()))
        row.setdefault("event_time", self.now().astimezone(UTC).strftime(TIME_FORMAT))
        if set(row) != set(TABLES[table]):
            raise ValueError(f"columns for {table} must be {TABLES[table]}, got {sorted(row)}")
        with self._lock:
            self._buffer[table].append(row)

    def flush(self) -> None:
        with self._lock:
            for table, columns in TABLES.items():
                days: dict[str, list[dict]] = {}
                for row in self._buffer[table]:
                    days.setdefault(row["event_time"][:10], []).append(row)
                for day, rows in days.items():
                    self._write_batch(table, day, columns, rows)
                today = self.now().astimezone(UTC).date().isoformat()
                if not list(self._day_dir(table, today).glob("batch-*.csv")):
                    self._write_batch(table, today, columns, [])
                self._buffer[table] = []

    def _day_dir(self, table: str, day: str) -> Path:
        return self.events_dir / table / f"event_date={day}"

    def _write_batch(self, table: str, day: str, columns: list[str], rows: list[dict]) -> None:
        folder = self._day_dir(table, day)
        folder.mkdir(parents=True, exist_ok=True)
        numbers = [int(p.stem.removeprefix("batch-")) for p in folder.glob("batch-*.csv")]
        name = f"batch-{max(numbers, default=0) + 1:04d}.csv"
        tmp = folder / f".{name}.tmp"
        with tmp.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        tmp.rename(folder / name)
