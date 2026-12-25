import pytest

from skrypty import import_history as importer
from skrypty.import_history import (
    parse_rate,
    parse_history_file,
    merge_history,
    main,
)


HEADER = "Data;Nr tabeli NBP;EUR/PLN;GBP/PLN;USD/PLN\n"


def write_import(path, body, header=HEADER, bom=True):
    file = path / "import.csv"
    file.write_text(("\ufeff" if bom else "") + header + body, encoding="utf-8")
    return file


#parse_rate()

@pytest.mark.parametrize(
    "text, expected",
    [
        pytest.param("4,2869", "4.2869", id="decimal-comma"),
        pytest.param("4,25", "4.2500", id="pad-to-four-places"),
        pytest.param(" 4.25 ", "4.2500", id="decimal-point-with-spaces"),
    ],
)
def test_parse_rate_valid(text, expected):
    assert parse_rate(text, "EUR", "2026-06-26") == expected


@pytest.mark.parametrize("text", ["", "abc", "0", "-4,25", "NaN", "inf"])
def test_parse_rate_invalid(text):

    with pytest.raises(ValueError):
        parse_rate(text, "EUR", "2026-06-26")


#parse_history_file()

# File with BOM, semicolons and decimal commas
def test_parse_history_file(tmp_path):

    file = write_import(
        tmp_path,
        "2026-06-26;122/A/NBP/2026;4,2869;4,9695;3,7599\n"
        "2026-06-29;123/A/NBP/2026;4,2890;4,9707;3,7636\n",
    )

    result = parse_history_file(file)

    assert result == {
        "EUR": {"2026-06-26": "4.2869", "2026-06-29": "4.2890"},
        "USD": {"2026-06-26": "3.7599", "2026-06-29": "3.7636"},
        "GBP": {"2026-06-26": "4.9695", "2026-06-29": "4.9707"},
    }


# Empty lines are skipped
def test_parse_history_file_skips_empty_rows(tmp_path):

    file = write_import(
        tmp_path,
        "2026-06-26;122/A/NBP/2026;4,2869;4,9695;3,7599\n"
        ";;;;\n",
        bom=False,
    )

    result = parse_history_file(file)

    assert list(result["EUR"]) == ["2026-06-26"]


# Missing date or currency column
@pytest.mark.parametrize("missing", ["Data", "EUR/PLN", "GBP/PLN", "USD/PLN"])
def test_parse_history_file_missing_column(tmp_path, missing):
    columns = HEADER.strip().split(";")
    values = ["2026-06-26", "122/A/NBP/2026", "4,2869", "4,9695", "3,7599"]
    values.pop(columns.index(missing))
    columns.remove(missing)
    file = write_import(
        tmp_path, ";".join(values) + "\n", header=";".join(columns) + "\n"
    )

    with pytest.raises(ValueError, match=f"Brak kolumn: {missing}"):
        parse_history_file(file)


# Invalid date
def test_parse_history_file_invalid_date(tmp_path):

    file = write_import(
        tmp_path,
        "26.06.2026;122/A/NBP/2026;4,2869;4,9695;3,7599\n",
    )

    with pytest.raises(ValueError):
        parse_history_file(file)


# Duplicate date
def test_parse_history_file_duplicate_date(tmp_path):

    file = write_import(
        tmp_path,
        "2026-06-26;122/A/NBP/2026;4,2869;4,9695;3,7599\n"
        "2026-06-26;122/A/NBP/2026;4,2869;4,9695;3,7599\n",
    )

    with pytest.raises(ValueError, match="Powtórzona data"):
        parse_history_file(file)


#merge_history()

def test_merge_history_adds_new_dates():

    existing = {"2026-11-24": "4.4633"}
    imported = {"2026-11-23": "4.4600", "2026-11-24": "4.4633"}

    result = merge_history(existing, imported, "EUR")

    assert result == {"2026-11-23": "4.4600", "2026-11-24": "4.4633"}


def test_merge_history_conflict():

    existing = {"2026-11-24": "4.4633"}
    imported = {"2026-11-24": "4.4700"}

    with pytest.raises(ValueError, match="Konflikt EUR 2026-11-24"):
        merge_history(existing, imported, "EUR")


#main() - E2E

# Merge into existing files, idempotent on second run
def test_main_merges_and_is_idempotent(tmp_path, monkeypatch, capsys):

    data = tmp_path / "dane"
    data.mkdir()
    monkeypatch.setattr(importer, "DATA_PATH", data)

    (data / "eur.csv").write_text("2026-11-24,4.4633\n", encoding="utf-8")

    file = write_import(
        tmp_path,
        "2026-11-23;227/A/NBP/2026;4,4600;5,3300;4,0800\n"
        "2026-11-24;228/A/NBP/2026;4,4633;5,3338;4,0819\n",
    )

    assert main([str(file)]) == 0

    assert (data / "eur.csv").read_text(encoding="utf-8") == (
        "2026-11-23,4.4600\n"
        "2026-11-24,4.4633\n"
    )
    assert (data / "usd.csv").read_text(encoding="utf-8") == (
        "2026-11-23,4.0800\n"
        "2026-11-24,4.0819\n"
    )
    assert (data / "gbp.csv").read_text(encoding="utf-8") == (
        "2026-11-23,5.3300\n"
        "2026-11-24,5.3338\n"
    )

    capsys.readouterr()
    assert main([str(file)]) == 0
    assert capsys.readouterr().out.count("brak zmian") == 3


# Conflict in one currency - nothing is written
def test_main_conflict_writes_nothing(tmp_path, monkeypatch):

    data = tmp_path / "dane"
    data.mkdir()
    monkeypatch.setattr(importer, "DATA_PATH", data)

    (data / "gbp.csv").write_text("2026-11-24,5.0000\n", encoding="utf-8")

    file = write_import(
        tmp_path,
        "2026-11-24;228/A/NBP/2026;4,4633;5,3338;4,0819\n",
    )

    with pytest.raises(ValueError, match="Konflikt GBP"):
        main([str(file)])

    assert not (data / "eur.csv").exists()
    assert not (data / "usd.csv").exists()
    assert (data / "gbp.csv").read_text(encoding="utf-8") == (
        "2026-11-24,5.0000\n"
    )


# Wrong number of arguments
@pytest.mark.parametrize("args", [[], ["a.csv", "b.csv"]], ids=["no-file", "too-many-files"])
def test_main_usage(args):
    assert main(args) == 2
