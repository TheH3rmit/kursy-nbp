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


@pytest.mark.parametrize("price", ["490.21", 490.21], ids=["string", "float"])
def test_validate_gold_price_valid(price):
    result = gold.validate_gold_price(price)

    assert isinstance(result, Decimal)
    assert result == Decimal("490.21")


@pytest.mark.parametrize(
    "price",
    [
        pytest.param("0", id="zero"),
        pytest.param(-10.21, id="negative"),
        pytest.param(float("nan"), id="nan"),
        pytest.param(float("inf"), id="infinity"),
        pytest.param(float("-inf"), id="negative-infinity"),
    ],
)
def test_validate_gold_price_invalid(price):
    with pytest.raises(ValueError):
        gold.validate_gold_price(price)


def test_prepare_gold_new_record(tmp_path, monkeypatch):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"

    result = gold.prepare_gold("490.2", "2026-12-16")

    assert result == {gold_file: "2026-12-16,490.20\n"}
    assert not gold_file.exists()


@pytest.mark.parametrize(
    "history, price, date, expected",
    [
        pytest.param(
            "2026-12-16,489.00\n", "490.25", "2026-12-16",
            "2026-12-16,490.25\n",
            id="update",
        ),
        pytest.param(
            "2026-12-14,487.10\n2026-12-15,488.50\n", "490.25", "2026-12-16",
            "2026-12-14,487.10\n2026-12-15,488.50\n2026-12-16,490.25\n",
            id="preserve-history",
        ),
        pytest.param(
            "2026-12-16,490.25\n2026-12-14,487.10\n", "488.50", "2026-12-15",
            "2026-12-14,487.10\n2026-12-15,488.50\n2026-12-16,490.25\n",
            id="sort",
        ),
        pytest.param(
            "2026-12-15,488.50\n2026-12-16,490.25\n", "490.25", "2026-12-16",
            "2026-12-15,488.50\n2026-12-16,490.25\n",
            id="duplicate",
        ),
    ],
)
def test_prepare_gold_history(tmp_path, monkeypatch, history, price, date, expected):
    monkeypatch.setattr(gold, "DATA_PATH", tmp_path)
    gold_file = tmp_path / "gold.csv"
    gold_file.write_text(history, encoding="utf-8")

    result = gold.prepare_gold(price, date)

    assert result == {gold_file: expected}
    assert gold_file.read_text(encoding="utf-8") == history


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
