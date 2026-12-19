"""Import historycznych kursów NBP do plików dane/*.csv.

Plik wejściowy ma format eksportu z danymi historycznymi:

    Data;Nr tabeli NBP;EUR/PLN;GBP/PLN;USD/PLN
    2026-06-26;122/A/NBP/2026;4,2869;4,9695;3,7599

Skrypt:
- sprawdza poprawność dat i kursów,
- zamienia przecinki dziesiętne na kropki i formatuje kursy do 4 miejsc,
- dopisuje rekordy do dane/eur.csv, usd.csv i gbp.csv bez duplikatów,
- przerywa działanie, jeżeli dla tej samej daty kurs w pliku wejściowym
  różni się od kursu już zapisanego (nic wtedy nie jest zapisywane).

Użycie:
    python -m skrypty.import_history "sciezka/do/pliku.csv"
"""

import csv
import sys

from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from pathlib import Path

from skrypty.fetch_rates import CURRENCIES, read_history


DATA_PATH = Path(__file__).resolve().parents[1] / "dane"
DATE_COLUMN = "Data"


def parse_rate(text, currency, day):
    try:
        value = Decimal(text.strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError(
            f"Niepoprawny kurs {currency} z {day}: {text!r}"
        ) from None

    if not value.is_finite() or value <= 0:
        raise ValueError(f"Niepoprawny kurs {currency} z {day}: {text!r}")

    return f"{value:.4f}"


def parse_history_file(file):
    """Zwraca {"EUR": {data: kurs}, "USD": {...}, "GBP": {...}}."""
    imported = {currency: {} for currency in CURRENCIES}

    # utf-8-sig usuwa znak BOM z początku pliku (eksport z Excela)
    with Path(file).open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")

        columns = {DATE_COLUMN} | {f"{c}/PLN" for c in CURRENCIES}
        missing = columns - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Brak kolumn: {', '.join(sorted(missing))}")

        for row in reader:
            day = (row[DATE_COLUMN] or "").strip()
            if not day:
                continue

            date.fromisoformat(day)

            if day in imported[CURRENCIES[0]]:
                raise ValueError(f"Powtórzona data w pliku: {day}")

            for currency in CURRENCIES:
                imported[currency][day] = parse_rate(
                    row[f"{currency}/PLN"] or "", currency, day
                )

    return imported


def merge_history(existing, imported, currency):
    """Łączy historię. Konflikt kursów dla tej samej daty to błąd."""
    merged = dict(existing)

    for day, rate in imported.items():
        if day in merged and Decimal(merged[day]) != Decimal(rate):
            raise ValueError(
                f"Konflikt {currency} {day}: w pliku {merged[day]}, "
                f"w imporcie {rate}"
            )
        merged[day] = rate

    return merged


def to_csv(history):
    buffer = StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(sorted(history.items()))
    return buffer.getvalue()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print("Użycie: python -m skrypty.import_history PLIK.csv")
        return 2

    imported = parse_history_file(argv[0])

    # Najpierw wszystko przygotuj i sprawdź, dopiero potem zapisz
    prepared = {}
    for currency in CURRENCIES:
        file = DATA_PATH / f"{currency.lower()}.csv"
        existing = read_history(file)
        merged = merge_history(existing, imported[currency], currency)
        prepared[file] = (to_csv(merged), len(merged) - len(existing))

    DATA_PATH.mkdir(parents=True, exist_ok=True)
    for file, (contents, added) in prepared.items():
        if file.exists() and file.read_text(encoding="utf-8") == contents:
            print(f"{file.name}: brak zmian")
            continue
        file.write_text(contents, encoding="utf-8")
        print(f"{file.name}: dodano rekordów: {added}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
