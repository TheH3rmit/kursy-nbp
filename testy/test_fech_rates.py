import pytest

from decimal import Decimal
from urllib.error import HTTPError
from unittest.mock import patch, mock_open, Mock

from skrypty import fetch_rates as pipeline
from skrypty.fetch_rates import (
    validate_rate,
    read_history,
    prepare_rates,
    save_rates,
    fetch_rates,
    main
)


#Validate_rate
#Correct rate
def test_validate_rate_valid_currency():
    # Arrange
    rates = {"EUR": 4.25}
    currency = "EUR"

    # Act
    result = validate_rate(rates, currency)

    # Assert
    assert result == Decimal("4.25")

#No currency
def test_validate_rate_missing_currency():
    # Arrange
    rates = {"USD": 3.70}
    currency = "EUR"

    # Act & Assert
    with pytest.raises(ValueError, match="Brak kursu: EUR"):
        validate_rate(rates, currency)

#Zero currency rate
def test_validate_rate_zero():
    # Arrange
    rates = {"EUR": 0}
    currency = "EUR"

    # Act & Assert
    with pytest.raises(ValueError):
        validate_rate(rates, currency)

#Negative currency rate
def test_validate_rate_negative():
    #Arrange
    rates = {"EUR": -4.25}
    currency = "EUR"

    #Act & Assert
    with pytest.raises(ValueError):
        validate_rate(rates,currency)


#NaN currency rate
def test_validate_rate_nan():
    # Arrange
    rates = {"EUR": float("nan")}
    currency = "EUR"

    # Act & Assert
    with pytest.raises(ValueError):
        validate_rate(rates, currency)

#INF currency rate
def test_validate_rate_infinity():
    # Arrange
    rates = {"EUR": float("inf")}
    currency = "EUR"

    # Act & Assert
    with pytest.raises(ValueError):
        validate_rate(rates, currency)


#read_history()

# Read existing history
def test_read_history_existing_file(tmp_path):
    # Arrange
    file = tmp_path / "eur.csv"

    file.write_text(
        "2026-11-23,4.2500\n"
        "2026-11-24,4.2600\n",
        encoding="utf-8"
    )

    # Act
    result = read_history(file)

    # Assert
    assert result == {
        "2026-11-23": "4.2500",
        "2026-11-24": "4.2600"
    }


# Missing file
def test_read_history_missing_file(tmp_path):
    # Arrange
    file = tmp_path / "eur.csv"

    # Act
    result = read_history(file)

    # Assert
    assert result == {}


# Empty file
def test_read_history_empty_file(tmp_path):
    # Arrange
    file = tmp_path / "eur.csv"
    file.write_text("", encoding="utf-8")

    # Act
    result = read_history(file)

    # Assert
    assert result == {}


# Invalid CSV row
def test_read_history_invalid_row(tmp_path):
    # Arrange
    file = tmp_path / "eur.csv"
    file.write_text("2026-11-23\n", encoding="utf-8")

    # Act & Assert
    with pytest.raises(ValueError):
        read_history(file)


# Duplicate dates
def test_read_history_duplicate_dates(tmp_path):
    # Arrange
    file = tmp_path / "eur.csv"

    file.write_text(
        "2026-11-23,4.2500\n"
        "2026-11-23,4.2600\n",
        encoding="utf-8"
    )

    # Act
    result = read_history(file)

    # Assert
    assert result == {
        "2026-11-23": "4.2600"
    }


#prepare_rates()

# Prepare all currencies
def test_prepare_rates_valid_currencies(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    rates = {
        "EUR": 4.25,
        "USD": 3.70,
        "GBP": 4.90
    }

    date_time = "2026-11-24"

    # Act
    result = prepare_rates(rates, date_time)

    # Assert
    assert len(result) == 3

    assert result[tmp_path / "eur.csv"] == "2026-11-24,4.2500\n"
    assert result[tmp_path / "usd.csv"] == "2026-11-24,3.7000\n"
    assert result[tmp_path / "gbp.csv"] == "2026-11-24,4.9000\n"


# Preserve previous records
def test_prepare_rates_preserve_history(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    file.write_text("2026-11-23,4.2000\n", encoding="utf-8")

    rates = {
        "EUR": 4.25,
        "USD": 3.70,
        "GBP": 4.90
    }

    date_time = "2026-11-24"

    # Act
    result = prepare_rates(rates, date_time)

    # Assert
    assert result[file] == (
        "2026-11-23,4.2000\n"
        "2026-11-24,4.2500\n"
    )


# Idempotent preparation
def test_prepare_rates_no_duplicates(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    file.write_text("2026-11-24,4.2500\n", encoding="utf-8")

    rates = {
        "EUR": 4.25,
        "USD": 3.70,
        "GBP": 4.90
    }

    date_time = "2026-11-24"

    # Act
    result = prepare_rates(rates, date_time)

    # Assert
    assert result[file] == "2026-11-24,4.2500\n"


# Missing required currency
def test_prepare_rates_missing_currency(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    rates = {
        "EUR": 4.25,
        "USD": 3.70
    }

    date_time = "2026-11-24"

    # Act & Assert
    with pytest.raises(ValueError, match="Brak kursu: GBP"):
        prepare_rates(rates, date_time)

    assert list(tmp_path.iterdir()) == []


#save_rates()

# Save new file
def test_save_rates_new_file(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"

    prepared = {
        file: "2026-11-24,4.2500\n"
    }

    # Act
    save_rates(prepared, "2026-11-24")

    # Assert
    assert file.exists()
    assert file.read_text(encoding="utf-8") == prepared[file]


# Update existing file
def test_save_rates_update_file(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    file.write_text("2026-11-23,4.2000\n", encoding="utf-8")

    prepared = {
        file: (
            "2026-11-23,4.2000\n"
            "2026-11-24,4.2500\n"
        )
    }

    # Act
    save_rates(prepared, "2026-11-24")

    # Assert
    assert file.read_text(encoding="utf-8") == prepared[file]


# Do not overwrite unchanged file
def test_save_rates_unchanged_file(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    contents = "2026-11-24,4.2500\n"

    file.write_text(contents, encoding="utf-8")

    prepared = {
        file: contents
    }

    # Act
    with patch.object(type(file), "write_text") as mock_write:
        save_rates(prepared, "2026-11-24")

        # Assert
        mock_write.assert_not_called()

    assert file.read_text(encoding="utf-8") == contents

    captured = capsys.readouterr()
    assert "brak zmian" in captured.out

#fetch_rates()

# Successful API response
def test_fetch_rates_success():
    # Arrange
    response = """
    [
        {
            "table": "A",
            "effectiveDate": "2026-11-24",
            "rates": [
                {"code": "EUR", "mid": 4.25},
                {"code": "USD", "mid": 3.70},
                {"code": "GBP", "mid": 4.90}
            ]
        }
    ]
    """

    with patch(
        "skrypty.fetch_rates.urlopen",
        mock_open(read_data=response)
    ) as mock_urlopen:

        # Act
        result = fetch_rates()

        # Assert
        assert result["table"] == "A"
        assert result["effectiveDate"] == "2026-11-24"
        assert len(result["rates"]) == 3

        assert result["rates"][0]["code"] == "EUR"
        assert result["rates"][0]["mid"] == 4.25

        mock_urlopen.assert_called_once_with(
            pipeline.API_URL,
            timeout=15
        )


# HTTP 404 - no table
def test_fetch_rates_not_found():
    # Arrange
    error = HTTPError(
        url=pipeline.API_URL,
        code=404,
        msg="Not Found",
        hdrs=None,
        fp=None
    )

    with patch(
        "skrypty.fetch_rates.urlopen",
        side_effect=error
    ):
        # Act
        result = fetch_rates()

        # Assert
        assert result is None


# HTTP 500 - server error
def test_fetch_rates_server_error():
    # Arrange
    error = HTTPError(
        url=pipeline.API_URL,
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None
    )

    # Act & Assert
    with patch(
        "skrypty.fetch_rates.urlopen",
        side_effect=error
    ):
        with pytest.raises(HTTPError) as exception:
            fetch_rates()

    assert exception.value.code == 500



#E2E test
# Complete data transformation
def test_main_success(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    table = {
        "table": "A",
        "effectiveDate": "2026-11-24",
        "rates": [
            {"code": "EUR", "mid": 4.25},
            {"code": "USD", "mid": 3.70},
            {"code": "GBP", "mid": 4.90}
        ]
    }

    monkeypatch.setattr(
        pipeline,
        "fetch_rates",
        lambda: table
    )

    # Act
    main()

    # Assert
    assert (tmp_path / "eur.csv").read_text(
        encoding="utf-8"
    ) == "2026-11-24,4.2500\n"

    assert (tmp_path / "usd.csv").read_text(
        encoding="utf-8"
    ) == "2026-11-24,3.7000\n"

    assert (tmp_path / "gbp.csv").read_text(
        encoding="utf-8"
    ) == "2026-11-24,4.9000\n"


# No table available
def test_main_no_table(monkeypatch):
    # Arrange
    monkeypatch.setattr(
        pipeline,
        "fetch_rates",
        lambda: None
    )

    mock_prepare = Mock()
    mock_save = Mock()

    monkeypatch.setattr(
        pipeline,
        "prepare_rates",
        mock_prepare
    )

    monkeypatch.setattr(
        pipeline,
        "save_rates",
        mock_save
    )

    # Act
    main()

    # Assert
    mock_prepare.assert_not_called()
    mock_save.assert_not_called()

