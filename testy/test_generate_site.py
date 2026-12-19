import json
import re

import pytest

from datetime import datetime, timezone
from decimal import Decimal

from skrypty.generate_site import (
    load_rates,
    summarize,
    change_cell,
    format_number,
    format_date,
    build_html,
    generate,
)


GENERATED_AT = datetime(2026, 12, 18, 14, 0, tzinfo=timezone.utc)


def write_data(path, eur, usd, gbp):
    (path / "eur.csv").write_text(eur, encoding="utf-8")
    (path / "usd.csv").write_text(usd, encoding="utf-8")
    (path / "gbp.csv").write_text(gbp, encoding="utf-8")


def embedded_data(html):
    match = re.search(
        r'<script id="rates-data" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    assert match
    return json.loads(match.group(1))


#load_rates()

# Sorted rates as Decimal
def test_load_rates_sorted(tmp_path):

    (tmp_path / "eur.csv").write_text(
        "2026-12-18,4.4470\n"
        "2026-12-17,4.4504\n",
        encoding="utf-8"
    )

    result = load_rates("EUR", tmp_path)

    assert result == [
        ("2026-12-17", Decimal("4.4504")),
        ("2026-12-18", Decimal("4.4470")),
    ]


# Missing file
def test_load_rates_missing_file(tmp_path):

    with pytest.raises(ValueError, match="Brak pliku"):
        load_rates("EUR", tmp_path)


# Empty file
def test_load_rates_empty_file(tmp_path):

    (tmp_path / "eur.csv").write_text("", encoding="utf-8")

    with pytest.raises(ValueError, match="Brak kursów"):
        load_rates("EUR", tmp_path)


# Invalid date
def test_load_rates_invalid_date(tmp_path):

    (tmp_path / "eur.csv").write_text("18.12.2026,4.4470\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Niepoprawny wiersz"):
        load_rates("EUR", tmp_path)


# Invalid rate
@pytest.mark.parametrize("rate", ["abc", "0", "-4.25", "nan", "inf"])
def test_load_rates_invalid_rate(tmp_path, rate):

    (tmp_path / "eur.csv").write_text(f"2026-12-18,{rate}\n", encoding="utf-8")

    with pytest.raises(ValueError):
        load_rates("EUR", tmp_path)


#summarize() and change_cell()

# Change between two last rates
def test_summarize_change():

    rows = [
        ("2026-12-17", Decimal("4.4504")),
        ("2026-12-18", Decimal("4.4470")),
    ]

    result = summarize("EUR", rows)

    assert result["date"] == "2026-12-18"
    assert result["rate"] == Decimal("4.4470")
    assert result["change"] == Decimal("-0.0034")
    assert result["percent"].quantize(Decimal("0.01")) == Decimal("-0.08")


# Single rate - no change
def test_summarize_single_rate():

    result = summarize("EUR", [("2026-12-18", Decimal("4.4470"))])

    assert result["change"] is None
    assert change_cell(result) == '<td class="num change">–</td>'


# Rate increase
def test_change_cell_up():

    rows = [
        ("2026-12-17", Decimal("4.0000")),
        ("2026-12-18", Decimal("4.0400")),
    ]

    cell = change_cell(summarize("USD", rows))

    assert 'class="num change up"' in cell
    assert "▲ +0,0400 (+1,00%)" in cell


# Rate decrease
def test_change_cell_down():

    rows = [
        ("2026-12-17", Decimal("4.0400")),
        ("2026-12-18", Decimal("4.0000")),
    ]

    cell = change_cell(summarize("USD", rows))

    assert 'class="num change down"' in cell
    assert "▼ −0,0400 (−0,99%)" in cell


# No change
def test_change_cell_flat():

    rows = [
        ("2026-12-17", Decimal("4.0000")),
        ("2026-12-18", Decimal("4.0000")),
    ]

    cell = change_cell(summarize("USD", rows))

    assert 'class="num change flat"' in cell
    assert "0,0000 (0,00%)" in cell


#Formatting

def test_format_number_polish():

    assert format_number(Decimal("4.447")) == "4,4470"
    assert format_number(Decimal("1.234"), 2) == "1,23"


def test_format_date_polish():

    assert format_date("2026-12-01") == "01.12.2026"


#build_html()

# Page contains current rates and full history
def test_build_html_content():

    all_rows = {
        "EUR": [("2026-12-17", Decimal("4.4504")),
                ("2026-12-18", Decimal("4.4470"))],
        "USD": [("2026-12-17", Decimal("4.1587")),
                ("2026-12-18", Decimal("4.1458"))],
        "GBP": [("2026-12-17", Decimal("5.3158")),
                ("2026-12-18", Decimal("5.3045"))],
    }

    html = build_html(all_rows, GENERATED_AT)

    assert html.startswith("<!DOCTYPE html>")
    assert '<html lang="pl">' in html
    assert "$" not in html

    assert "4,4470 zł" in html
    assert "4,1458 zł" in html
    assert "5,3045 zł" in html
    assert "Ostatnie notowanie: <strong>18.12.2026</strong>" in html
    assert "18.12.2026 14:00 UTC" in html

    data = embedded_data(html)
    assert list(data) == ["EUR", "USD", "GBP"]
    assert data["EUR"]["dates"] == ["2026-12-17", "2026-12-18"]
    assert data["EUR"]["rates"] == [4.4504, 4.447]


# JSON cannot close the <script> tag
def test_build_html_escapes_script_end(monkeypatch):

    from skrypty import generate_site

    monkeypatch.setitem(generate_site.CURRENCY_NAMES, "EUR", "</script>")

    all_rows = {
        "EUR": [("2026-12-18", Decimal("4.4470"))],
        "USD": [("2026-12-18", Decimal("4.1458"))],
        "GBP": [("2026-12-18", Decimal("5.3045"))],
    }

    html = build_html(all_rows, GENERATED_AT)

    assert embedded_data(html)["EUR"]["name"] == "</script>"


#generate() - E2E

# Writes index.html from CSV files
def test_generate_writes_page(tmp_path):

    data = tmp_path / "dane"
    out = tmp_path / "strona"
    data.mkdir()

    write_data(
        data,
        "2026-12-17,4.4504\n2026-12-18,4.4470\n",
        "2026-12-17,4.1587\n2026-12-18,4.1458\n",
        "2026-12-17,5.3158\n2026-12-18,5.3045\n",
    )

    file = generate(data, out, GENERATED_AT)

    assert file == out / "index.html"
    html = file.read_text(encoding="utf-8")
    assert "4,4470 zł" in html
    assert embedded_data(html)["GBP"]["rates"] == [5.3158, 5.3045]


# Same data gives the same page
def test_generate_is_deterministic(tmp_path):

    data = tmp_path / "dane"
    data.mkdir()
    write_data(
        data,
        "2026-12-18,4.4470\n",
        "2026-12-18,4.1458\n",
        "2026-12-18,5.3045\n",
    )

    first = generate(data, tmp_path / "a", GENERATED_AT).read_text("utf-8")
    second = generate(data, tmp_path / "b", GENERATED_AT).read_text("utf-8")

    assert first == second


# Missing currency file stops generation
def test_generate_missing_currency(tmp_path):

    data = tmp_path / "dane"
    data.mkdir()
    (data / "eur.csv").write_text("2026-12-18,4.4470\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Brak pliku"):
        generate(data, tmp_path / "strona", GENERATED_AT)

    assert not (tmp_path / "strona" / "index.html").exists()
