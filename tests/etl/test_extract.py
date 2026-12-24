import pytest

from ETL.exceptions import ExtractionError
from ETL.extract import SOURCES, load_all_sources


def test_reads_every_source(raw_dir, sources):
    loaded = load_all_sources(raw_dir)
    assert set(loaded) == set(SOURCES)
    assert loaded["order_items"].height == sources["order_items"].height


def test_reports_all_missing_files_at_once(raw_dir):
    (raw_dir / "olist_orders_dataset.csv").unlink()
    (raw_dir / "olist_sellers_dataset.csv").unlink()
    with pytest.raises(ExtractionError, match=r"olist_orders_dataset\.csv, olist_sellers_dataset\.csv"):
        load_all_sources(raw_dir)


def test_missing_column_is_an_extraction_error(raw_dir):
    (raw_dir / "olist_sellers_dataset.csv").write_text("seller_id\ns1\n")
    with pytest.raises(ExtractionError, match="sellers"):
        load_all_sources(raw_dir)


def test_empty_file_is_an_extraction_error(raw_dir):
    (raw_dir / "olist_sellers_dataset.csv").write_text("seller_id,seller_zip_code_prefix\n")
    with pytest.raises(ExtractionError, match="no rows"):
        load_all_sources(raw_dir)
