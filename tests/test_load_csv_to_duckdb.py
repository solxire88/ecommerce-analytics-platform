import pytest

duckdb = pytest.importorskip("duckdb")

import load_csv_to_duckdb as loader  # noqa: E402


def _write_csvs(folder):
    """One row per table, with just the header the loader needs."""
    for table, (csv_name, types) in loader.TABLES.items():
        values = {"TIMESTAMP": "2018-01-02 03:04:05", "BIGINT": "1", "DOUBLE": "1.5"}
        columns = ["id_column", *types]
        row = ["01037", *(values[t] for t in types.values())]
        (folder / csv_name).write_text(",".join(columns) + "\n" + ",".join(row) + "\n")


def test_load_creates_every_raw_table(tmp_path):
    _write_csvs(tmp_path)
    db = tmp_path / "out" / "olist.duckdb"

    counts = loader.load(tmp_path, db)

    assert counts == {table: 1 for table in loader.TABLES}


def test_timestamps_are_nanoseconds_and_text_keeps_leading_zeros(tmp_path):
    _write_csvs(tmp_path)
    db = tmp_path / "olist.duckdb"
    loader.load(tmp_path, db)

    row = duckdb.connect(str(db)).execute(
        "select id_column, order_purchase_timestamp from raw_olist.orders"
    ).fetchone()

    assert row == ("01037", 1514862245000000000)


def test_missing_csv_fails_before_writing(tmp_path):
    db = tmp_path / "olist.duckdb"

    with pytest.raises(FileNotFoundError):
        loader.load(tmp_path, db)

    assert not db.exists()
