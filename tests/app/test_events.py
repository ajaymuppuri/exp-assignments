import csv
import re
import threading
import uuid
from datetime import UTC, datetime

import pytest

from app.events import EventWriter

NOW = datetime(2026, 12, 18, 10, 0, 0, tzinfo=UTC)


def make_writer(tmp_path):
    return EventWriter(tmp_path, now=lambda: NOW)


def exposure(visitor="visitor-5", **extra):
    return {
        "experiment": "pricing_button_text",
        "variant": "control",
        "visitor_id": visitor,
        **extra,
    }


def read(path):
    with path.open(newline="") as f:
        return list(csv.reader(f))


def day(tmp_path, table, date="2026-12-18"):
    return tmp_path / table / f"event_date={date}"


def test_first_flush_writes_row_and_header_only_conversions(tmp_path):
    writer = make_writer(tmp_path)
    writer.add("exposures", exposure())
    writer.flush()
    rows = read(day(tmp_path, "exposures") / "batch-0001.csv")
    assert rows[0] == ["event_id", "event_time", "experiment", "variant", "visitor_id"]
    assert len(rows) == 2
    event_id, event_time, experiment, variant, visitor = rows[1]
    assert event_time == "2026-12-18T10:00:00Z"
    assert uuid.UUID(event_id).version == 4
    assert (experiment, variant, visitor) == ("pricing_button_text", "control", "visitor-5")
    conversions = read(day(tmp_path, "conversions") / "batch-0001.csv")
    assert conversions == [["event_id", "event_time", "visitor_id", "event_name"]]


def test_second_flush_writes_next_batch(tmp_path):
    writer = make_writer(tmp_path)
    writer.add("exposures", exposure())
    writer.flush()
    first = (day(tmp_path, "exposures") / "batch-0001.csv").read_text()
    writer.add("exposures", exposure("visitor-6"))
    writer.flush()
    assert len(read(day(tmp_path, "exposures") / "batch-0002.csv")) == 2
    assert (day(tmp_path, "exposures") / "batch-0001.csv").read_text() == first
    assert sorted(p.name for p in day(tmp_path, "conversions").iterdir()) == ["batch-0001.csv"]


def test_numbering_follows_highest_existing_batch(tmp_path):
    folder = day(tmp_path, "exposures")
    folder.mkdir(parents=True)
    (folder / "batch-0007.csv").write_text("")
    writer = make_writer(tmp_path)
    writer.add("exposures", exposure())
    writer.flush()
    assert (folder / "batch-0008.csv").exists()


def test_rows_split_by_event_date(tmp_path):
    writer = make_writer(tmp_path)
    writer.add("exposures", exposure("a", event_time="2026-12-18T23:59:59Z"))
    writer.add("exposures", exposure("b", event_time="2026-12-19T00:00:01Z"))
    writer.flush()
    first = read(day(tmp_path, "exposures") / "batch-0001.csv")
    second = read(day(tmp_path, "exposures", "2026-12-19") / "batch-0001.csv")
    assert [r[4] for r in first[1:]] == ["a"]
    assert [r[4] for r in second[1:]] == ["b"]


def test_empty_flush_writes_nothing_when_today_exists(tmp_path):
    writer = make_writer(tmp_path)
    writer.flush()
    before = sorted(tmp_path.rglob("*"))
    writer.flush()
    assert sorted(tmp_path.rglob("*")) == before


def test_no_tmp_files_left(tmp_path):
    writer = make_writer(tmp_path)
    writer.add("exposures", exposure())
    writer.flush()
    assert list(tmp_path.rglob("*.tmp")) == []


@pytest.mark.parametrize(
    ("table", "row"),
    [
        ("nope", exposure()),
        ("exposures", {"experiment": "e", "variant": "v"}),
        ("exposures", exposure(extra="x")),
    ],
)
def test_invalid_rows_raise(tmp_path, table, row):
    with pytest.raises(ValueError):
        make_writer(tmp_path).add(table, row)


def test_threads_add_concurrently(tmp_path):
    writer = make_writer(tmp_path)

    def work():
        for _ in range(100):
            writer.add("exposures", exposure())

    threads = [threading.Thread(target=work) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    writer.flush()
    rows = read(day(tmp_path, "exposures") / "batch-0001.csv")[1:]
    assert len(rows) == 1000
    assert len({r[0] for r in rows}) == 1000
    assert all(re.fullmatch(r"[0-9a-f-]{36}", r[0]) for r in rows)
