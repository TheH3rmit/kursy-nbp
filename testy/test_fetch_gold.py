from decimal import Decimal
from io import BytesIO
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import pytest

from skrypty import fetch_gold as gold
from skrypty import fetch_rates


def test_fetch_gold_success():
    response = BytesIO(b'[{"data": "2026-12-16", "cena": 490.25}]')

    with patch.object(gold, "urlopen", return_value=response) as urlopen:
        result = gold.fetch_gold()

    urlopen.assert_called_once_with(gold.API_URL, timeout=15)
    assert result == {"data": "2026-12-16", "cena": 490.25}


def test_fetch_gold_not_found():
    error = HTTPError(gold.API_URL, 404, "Not Found", hdrs=None, fp=None)

    with patch.object(gold, "urlopen", side_effect=error):
        assert gold.fetch_gold() is None


def test_fetch_gold_server_error():
    error = HTTPError(gold.API_URL, 500, "Internal Server Error", hdrs=None, fp=None)

    with patch.object(gold, "urlopen", side_effect=error):
        with pytest.raises(HTTPError) as exc_info:
            gold.fetch_gold()

    assert exc_info.value.code == 500


def test_validate_gold_price_valid_string():
    result = gold.validate_gold_price("490.21")

    assert isinstance(result, Decimal)
    assert result == Decimal("490.21")


def test_validate_gold_price_valid_float():
    result = gold.validate_gold_price(490.21)

    assert isinstance(result, Decimal)
    assert result == Decimal("490.21")


def test_validate_gold_price_zero():
    with pytest.raises(ValueError):
        gold.validate_gold_price("0")


def test_validate_gold_price_negative():
    with pytest.raises(ValueError):
        gold.validate_gold_price(-10.21)


def test_validate_gold_price_nan():
    with pytest.raises(ValueError):
        gold.validate_gold_price(float("nan"))


def test_validate_gold_price_infinity():
    with pytest.raises(ValueError):
        gold.validate_gold_price(float("inf"))


def test_validate_gold_price_negative_infinity():
    with pytest.raises(ValueError):
        gold.validate_gold_price(float("-inf"))


def test_prepare_gold_new_record(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    result = gold.prepare_gold("490.2", "2026-12-16")

    assert result == {gold_file: "2026-12-16,490.20\n"}
    assert not gold_file.exists()


def test_prepare_gold_update_record(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    original = "2026-12-16,489.00\n"
    gold_file.write_text(original, encoding="utf-8")

    result = gold.prepare_gold("490.25", "2026-12-16")

    assert result[gold_file] == "2026-12-16,490.25\n"
    assert gold_file.read_text(encoding="utf-8") == original


def test_prepare_gold_keep_history(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    history = "2026-12-14,487.10\n2026-12-15,488.50\n"
    gold_file.write_text(history, encoding="utf-8")

    result = gold.prepare_gold("490.25", "2026-12-16")

    assert result[gold_file] == history + "2026-12-16,490.25\n"


def test_prepare_gold_sort_records(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    gold_file.write_text(
        "2026-12-16,490.25\n"
        "2026-12-14,487.10\n",
        encoding="utf-8",
    )

    result = gold.prepare_gold("488.50", "2026-12-15")

    assert result[gold_file] == (
        "2026-12-14,487.10\n"
        "2026-12-15,488.50\n"
        "2026-12-16,490.25\n"
    )


def test_prepare_gold_duplicate(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    history = "2026-12-15,488.50\n2026-12-16,490.25\n"
    gold_file.write_text(history, encoding="utf-8")

    result = gold.prepare_gold("490.25", "2026-12-16")

    assert result[gold_file] == history


def test_main_success(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    monkeypatch.setattr(fetch_rates, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    gold_file.write_text("2026-12-15,488.50\n", encoding="utf-8")
    record = {"data": "2026-12-16", "cena": 490.2}
    monkeypatch.setattr(gold, "fetch_gold", lambda: record)

    gold.main()

    assert gold_file.read_text(encoding="utf-8") == (
        "2026-12-15,488.50\n"
        "2026-12-16,490.20\n"
    )


def test_main_no_price(monkeypatch):
    monkeypatch.setattr(gold, "fetch_gold", lambda: None)
    mock_prepare = Mock()
    mock_save = Mock()
    monkeypatch.setattr(gold, "prepare_gold", mock_prepare)
    monkeypatch.setattr(gold, "save_rates", mock_save)

    gold.main()

    mock_prepare.assert_not_called()
    mock_save.assert_not_called()
