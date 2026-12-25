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
    
    rates = {"EUR": 4.25}
    currency = "EUR"

    
    result = validate_rate(rates, currency)

    
    assert result == Decimal("4.25")

#No currency
def test_validate_rate_missing_currency():
    
    rates = {"USD": 3.70}
    currency = "EUR"

    with pytest.raises(ValueError, match="Brak kursu: EUR"):
        validate_rate(rates, currency)

# Reject zero, negative, NaN and infinite rates
@pytest.mark.parametrize(
    "rate",
    [
        pytest.param(0, id="zero"),
        pytest.param(-4.25, id="negative"),
        pytest.param(float("nan"), id="nan"),
        pytest.param(float("inf"), id="infinity"),
        pytest.param(float("-inf"), id="negative-infinity"),
    ],
)
def test_validate_rate_invalid(rate):
    with pytest.raises(ValueError):
        validate_rate({"EUR": rate}, "EUR")


# read_history()

# Read existing, missing or empty files and handle duplicate dates
@pytest.mark.parametrize(
    "contents, expected",
    [
        pytest.param(None, {}, id="missing"),
        pytest.param("", {}, id="empty"),
        pytest.param(
            "2026-11-23,4.2500\n2026-11-24,4.2600\n",
            {"2026-11-23": "4.2500", "2026-11-24": "4.2600"},
            id="existing",
        ),
        pytest.param(
            "2026-11-23,4.2500\n2026-11-23,4.2600\n",
            {"2026-11-23": "4.2600"},
            id="duplicate-date",
        ),
    ],
)
def test_read_history(tmp_path, contents, expected):
    file = tmp_path / "eur.csv"
    if contents is not None:
        file.write_text(contents, encoding="utf-8")

    assert read_history(file) == expected


# Invalid CSV row
@pytest.mark.parametrize(
    "row",
    ["2026-11-23\n", "2026-11-23,4.2500,extra\n"],
    ids=["missing-column", "extra-column"],
)
def test_read_history_invalid_row(tmp_path, row):
    file = tmp_path / "eur.csv"
    file.write_text(row, encoding="utf-8")

    with pytest.raises(ValueError):
        read_history(file)


#prepare_rates()

# Prepare all currencies
def test_prepare_rates_valid_currencies(tmp_path, monkeypatch):
    
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    rates = {
        "EUR": 4.25,
        "USD": 3.70,
        "GBP": 4.90
    }

    date_time = "2026-11-24"

    
    result = prepare_rates(rates, date_time)

    
    assert len(result) == 3

    assert result[tmp_path / "eur.csv"] == "2026-11-24,4.2500\n"
    assert result[tmp_path / "usd.csv"] == "2026-11-24,3.7000\n"
    assert result[tmp_path / "gbp.csv"] == "2026-11-24,4.9000\n"


# Preserve previous records and update a date without duplicates
@pytest.mark.parametrize(
    "history, expected",
    [
        pytest.param(
            "2026-11-23,4.2000\n", "2026-11-23,4.2000\n2026-11-24,4.2500\n",
            id="preserve-history",
        ),
        pytest.param("2026-11-24,4.2500\n", "2026-11-24,4.2500\n", id="duplicate"),
        pytest.param("2026-11-24,4.2000\n", "2026-11-24,4.2500\n", id="update"),
    ],
)
def test_prepare_rates_history(tmp_path, monkeypatch, history, expected):
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)
    file = tmp_path / "eur.csv"
    file.write_text(history, encoding="utf-8")
    rates = {"EUR": 4.25, "USD": 3.70, "GBP": 4.90}

    result = prepare_rates(rates, "2026-11-24")

    assert result[file] == expected
    assert file.read_text(encoding="utf-8") == history


# Missing required currency
@pytest.mark.parametrize("missing", ["EUR", "USD", "GBP"])
def test_prepare_rates_missing_currency(tmp_path, monkeypatch, missing):
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)
    rates = {"EUR": 4.25, "USD": 3.70, "GBP": 4.90}
    del rates[missing]

    with pytest.raises(ValueError, match=f"Brak kursu: {missing}"):
        prepare_rates(rates, "2026-11-24")

    assert list(tmp_path.iterdir()) == []


# save_rates()

# Save a new file or update an existing one
@pytest.mark.parametrize("history", ["", "2026-11-23,4.2000\n"], ids=["new", "update"])
def test_save_rates(tmp_path, monkeypatch, history):
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)
    file = tmp_path / "eur.csv"
    if history:
        file.write_text(history, encoding="utf-8")
    contents = history + "2026-11-24,4.2500\n"

    save_rates({file: contents}, "2026-11-24")

    assert file.exists()
    assert file.read_text(encoding="utf-8") == contents


# Do not overwrite unchanged file
def test_save_rates_unchanged_file(tmp_path, monkeypatch, capsys):
    
    monkeypatch.setattr(pipeline, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    contents = "2026-11-24,4.2500\n"

    file.write_text(contents, encoding="utf-8")

    prepared = {
        file: contents
    }

    
    with patch.object(type(file), "write_text") as mock_write:
        save_rates(prepared, "2026-11-24")

        
        mock_write.assert_not_called()

    assert file.read_text(encoding="utf-8") == contents

    captured = capsys.readouterr()
    assert "brak zmian" in captured.out

#fetch_rates()

# Successful API response
def test_fetch_rates_success():
    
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

        
        result = fetch_rates()

        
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
        
        result = fetch_rates()

        
        assert result is None


# HTTP 500 - server error
def test_fetch_rates_server_error():
    
    error = HTTPError(
        url=pipeline.API_URL,
        code=500,
        msg="Internal Server Error",
        hdrs=None,
        fp=None
    )

     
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

    
    main()

    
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

    
    main()

    
    mock_prepare.assert_not_called()
    mock_save.assert_not_called()

