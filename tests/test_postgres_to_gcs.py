import io

import pandas as pd
import pytest

pytest.importorskip("psycopg2")
pytest.importorskip("pyarrow")
pytest.importorskip("google.cloud.storage")

import postgres_to_gcs as p  # noqa: E402


def frame(n):
    return pd.DataFrame({"id": range(n)})


def test_row_count_exact_passes():
    assert p.validate_row_count("sellers", frame(p.EXPECTED_ROWS["sellers"]))


def test_row_count_within_two_percent_passes():
    expected = p.EXPECTED_ROWS["orders"]
    assert p.validate_row_count("orders", frame(int(expected * 0.99)))


def test_row_count_too_low_fails():
    expected = p.EXPECTED_ROWS["orders"]
    assert not p.validate_row_count("orders", frame(int(expected * 0.9)))


def test_unknown_table_is_skipped():
    assert p.validate_row_count("not_a_table", frame(1))


def test_parquet_round_trip():
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    data = p.df_to_parquet_bytes(df)
    back = pd.read_parquet(io.BytesIO(data))
    pd.testing.assert_frame_equal(df, back)


def test_dry_run_does_not_touch_gcs():
    uri = p.upload_to_gcs(None, "bucket", "raw/olist/orders/x.parquet", b"data", dry_run=True)
    assert uri == "gs://bucket/raw/olist/orders/x.parquet"
