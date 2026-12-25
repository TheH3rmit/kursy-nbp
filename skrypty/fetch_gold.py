import json
import csv

from datetime import date
from decimal import Decimal
from urllib.request import urlopen
from urllib.error import HTTPError
from io import StringIO

from skrypty.fetch_rates import (
    DATA_PATH,
    read_history,
    save_rates
)

API_URL = "https://api.nbp.pl/api/cenyzlota/?format=json"

def fetch_gold():
    try:
        with urlopen(API_URL, timeout=15) as response:
            return json.load(response)[0]

    except HTTPError as error:
        if error.code == 404:
            print("No gold price available")
            return None

        raise

def validate_gold_price(price):
    value = Decimal(str(price))

    if not value.is_finite() or value <= 0:
        raise ValueError(f"Invalid gold price: {value}")

    return value

def prepare_gold(price, date_time):
    value = validate_gold_price(price)

    file = DATA_PATH / "gold.csv"
    history = read_history(file)

    history[date_time] = f"{value:.2f}"

    buffer = StringIO()

    writer = csv.writer(
        buffer,
        lineterminator="\n"
    )

    writer.writerows(sorted(history.items()))

    return {
        file: buffer.getvalue()
    }

def main():
    gold = fetch_gold()

    if gold is None:
        return

    date_time = gold["data"]
    date.fromisoformat(date_time)

    price = gold["cena"]

    prepared = prepare_gold(price, date_time)

    save_rates(prepared, date_time)


if __name__ == "__main__":
    main()
