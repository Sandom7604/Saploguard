import csv

import main


def test_initialize_csv_creates_header(tmp_path, monkeypatch):
    path = tmp_path / "readings.csv"
    monkeypatch.setattr(main, "CSV_PATH", path)

    main.initialize_csv()

    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))

    assert rows == [["timestamp_iso8601", "moisture_raw", "light_raw", "ir"]]


def test_initialize_csv_does_not_overwrite_existing_data(tmp_path, monkeypatch):
    path = tmp_path / "readings.csv"
    path.write_text("existing,data,must,stay\n", encoding="utf-8")
    monkeypatch.setattr(main, "CSV_PATH", path)

    main.initialize_csv()

    assert path.read_text(encoding="utf-8") == "existing,data,must,stay\n"


def test_save_csv_appends_row(tmp_path, monkeypatch):
    path = tmp_path / "readings.csv"
    monkeypatch.setattr(main, "CSV_PATH", path)
    main.initialize_csv()

    main.save_csv("2026-11-04T12:00:00+00:00", 600, 400, 1)

    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))

    assert rows[1] == ["2026-11-04T12:00:00+00:00", "600", "400", "1"]
