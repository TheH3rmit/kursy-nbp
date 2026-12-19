"""Generowanie strony HTML z kursami walut NBP.

Skrypt czyta dane/eur.csv, usd.csv i gbp.csv i tworzy plik
strona/index.html z tabelą aktualnych kursów oraz wykresami
historycznymi (Chart.js ładowany z CDN).

Użycie:
    python -m skrypty.generate_site
"""

import json

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from string import Template

from skrypty.fetch_rates import CURRENCIES, read_history


ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "dane"
OUTPUT_PATH = ROOT / "strona"

REPO_URL = "https://github.com/TheH3rmit/kursy-nbp"
NBP_URL = "https://api.nbp.pl/"

CHART_JS_URL = (
    "https://cdn.jsdelivr.net/npm/chart.js@4.6.3/dist/chart.umd.min.js"
)
CHART_JS_SRI = (
    "sha384-15+MaZPOQzB6LgzespevqKOM2SRE6r5627BhWsFOtm0OQQS0adbw35Gsmt3mxPVE"
)

CURRENCY_NAMES = {
    "EUR": "euro",
    "USD": "dolar amerykański",
    "GBP": "funt szterling",
}

CURRENCY_COLORS = {
    "EUR": "#2563eb",
    "USD": "#059669",
    "GBP": "#9333ea",
}


def load_rates(currency, data_path=None):
    """Zwraca posortowaną listę (data, Decimal) dla waluty."""
    file = (data_path or DATA_PATH) / f"{currency.lower()}.csv"

    if not file.exists():
        raise ValueError(f"Brak pliku z kursami: {file.name}")

    rows = []
    for day, text in read_history(file).items():
        try:
            date.fromisoformat(day)
            value = Decimal(text)
        except (ValueError, InvalidOperation):
            raise ValueError(
                f"Niepoprawny wiersz w {file.name}: {day},{text}"
            ) from None

        if not value.is_finite() or value <= 0:
            raise ValueError(f"Niepoprawny kurs w {file.name}: {day},{text}")

        rows.append((day, value))

    if not rows:
        raise ValueError(f"Brak kursów w pliku: {file.name}")

    return sorted(rows)


def format_number(value, places=4):
    return f"{value:.{places}f}".replace(".", ",")


def format_date(day):
    return date.fromisoformat(day).strftime("%d.%m.%Y")


def summarize(currency, rows):
    """Dane do wiersza tabeli z aktualnym kursem."""
    day, rate = rows[-1]
    summary = {
        "code": currency,
        "name": CURRENCY_NAMES[currency],
        "date": day,
        "rate": rate,
        "change": None,
        "percent": None,
    }

    if len(rows) > 1:
        previous = rows[-2][1]
        summary["change"] = rate - previous
        summary["percent"] = (rate - previous) / previous * 100

    return summary


def change_cell(summary):
    if summary["change"] is None:
        return '<td class="num change">–</td>'

    change = summary["change"]
    percent = summary["percent"].quantize(Decimal("0.01"))

    if change > 0:
        css, arrow, sign = "up", "▲", "+"
    elif change < 0:
        css, arrow, sign = "down", "▼", "−"
    else:
        css, arrow, sign = "flat", "", ""

    return (
        f'<td class="num change {css}">{arrow} {sign}'
        f"{format_number(abs(change))} "
        f"({sign}{format_number(abs(percent), 2)}%)</td>"
    )


def table_rows(summaries):
    lines = []
    for s in summaries:
        lines.append(
            "<tr>"
            f'<td><span class="dot" style="background:'
            f'{CURRENCY_COLORS[s["code"]]}"></span>'
            f'<strong>{s["code"]}</strong> '
            f'<span class="muted">{s["name"]}</span></td>'
            f'<td class="num rate">{format_number(s["rate"])} zł</td>'
            f"{change_cell(s)}"
            f'<td class="num date">{format_date(s["date"])}</td>'
            "</tr>"
        )
    return "\n          ".join(lines)


def chart_data(all_rows):
    return {
        currency: {
            "name": CURRENCY_NAMES[currency],
            "color": CURRENCY_COLORS[currency],
            "dates": [day for day, _ in rows],
            "rates": [float(rate) for _, rate in rows],
        }
        for currency, rows in all_rows.items()
    }


def chart_cards(currencies):
    return "\n        ".join(
        f'<figure class="card chart-card">'
        f"<figcaption><strong>{c}</strong>/PLN "
        f'<span class="muted">{CURRENCY_NAMES[c]}</span>'
        f'<span class="range-info" id="info-{c}"><span></span><span></span>'
        f"</span></figcaption>"
        f'<div class="chart-box"><canvas id="chart-{c}" role="img" '
        f'aria-label="Wykres kursu {c} w złotych"></canvas></div>'
        f"</figure>"
        for c in currencies
    )


def build_html(all_rows, generated_at):
    summaries = [summarize(c, rows) for c, rows in all_rows.items()]

    first_day = min(rows[0][0] for rows in all_rows.values())
    last_day = max(rows[-1][0] for rows in all_rows.values())

    # "</" w JSON zamieniamy, żeby nie zamknąć znacznika <script>
    data_json = json.dumps(
        chart_data(all_rows), ensure_ascii=False
    ).replace("</", "<\\/")

    return PAGE_TEMPLATE.substitute(
        last_date=format_date(last_day),
        first_date=format_date(first_day),
        generated=generated_at.strftime("%d.%m.%Y %H:%M UTC"),
        table_rows=table_rows(summaries),
        chart_cards=chart_cards(all_rows.keys()),
        data_json=data_json,
        chart_js_url=CHART_JS_URL,
        chart_js_sri=CHART_JS_SRI,
        repo_url=REPO_URL,
        nbp_url=NBP_URL,
    )


def generate(data_path=None, output_path=None, generated_at=None):
    output_path = output_path or OUTPUT_PATH
    generated_at = generated_at or datetime.now(timezone.utc)

    all_rows = {c: load_rates(c, data_path) for c in CURRENCIES}
    html = build_html(all_rows, generated_at)

    output_path.mkdir(parents=True, exist_ok=True)
    file = output_path / "index.html"
    file.write_text(html, encoding="utf-8")
    return file


def main():
    file = generate()
    print(f"Zapisano stronę: {file}")


PAGE_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kursy walut NBP – EUR, USD, GBP</title>
  <meta name="description" content="Aktualne i historyczne średnie kursy EUR, USD i GBP z tabeli A NBP.">
  <link rel="icon" href="data:,">
  <style>
    :root {
      --bg: #f5f7fa; --card: #ffffff; --text: #111827; --muted: #6b7280;
      --border: #e5e7eb; --up: #15803d; --down: #b91c1c; --accent: #1d4ed8;
      --grid: rgba(0, 0, 0, 0.06);
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #0f172a; --card: #1e293b; --text: #f1f5f9; --muted: #94a3b8;
        --border: #334155; --up: #4ade80; --down: #f87171; --accent: #93c5fd;
        --grid: rgba(255, 255, 255, 0.08);
      }
    }
    * { box-sizing: border-box; }
    body {
      margin: 0; background: var(--bg); color: var(--text);
      font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    }
    main { max-width: 1100px; margin: 0 auto; padding: 32px 20px 48px; }
    header h1 { margin: 0 0 4px; font-size: 1.9rem; }
    header p { margin: 0; color: var(--muted); }
    h2 { font-size: 1.2rem; margin: 36px 0 12px; }
    .muted { color: var(--muted); font-weight: normal; }
    .card {
      background: var(--card); border: 1px solid var(--border);
      border-radius: 12px; padding: 16px 20px; margin: 0;
    }
    .table-wrap { overflow-x: auto; padding: 4px 8px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 12px; text-align: left; white-space: nowrap; }
    th { color: var(--muted); font-size: 0.85rem; font-weight: 600;
         border-bottom: 1px solid var(--border); }
    tr + tr td { border-top: 1px solid var(--border); }
    .num { text-align: right; font-variant-numeric: tabular-nums; }
    .rate { font-size: 1.15rem; font-weight: 600; }
    .up { color: var(--up); } .down { color: var(--down); }
    .flat { color: var(--muted); }
    .dot { display: inline-block; width: 10px; height: 10px;
           border-radius: 50%; margin-right: 8px; }
    .toolbar { display: flex; flex-wrap: wrap; align-items: center;
               justify-content: space-between; gap: 12px; margin: 36px 0 12px; }
    .toolbar h2 { margin: 0; }
    .ranges { display: flex; gap: 6px; }
    .ranges button {
      font: inherit; font-size: 0.9rem; cursor: pointer;
      padding: 6px 12px; border-radius: 8px; color: var(--text);
      background: var(--card); border: 1px solid var(--border);
    }
    .ranges button[aria-pressed="true"] {
      background: var(--accent); border-color: var(--accent); color: var(--card);
    }
    .charts { display: grid; gap: 16px;
              grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }
    .chart-card figcaption { margin-bottom: 8px; }
    .range-info { display: block; color: var(--muted); font-size: 0.85rem; }
    .range-info span { display: block; }
    .chart-box { position: relative; height: 240px; }
    @media (max-width: 640px) {
      main { padding: 24px 14px 40px; }
      .table-wrap { padding: 0 16px; }
      thead { display: none; }
      tbody tr {
        display: grid; grid-template-columns: 1fr auto;
        gap: 2px 12px; padding: 12px 0;
      }
      tbody tr + tr { border-top: 1px solid var(--border); }
      tbody td, tr + tr td { padding: 0; border: 0; }
      tbody td.change { text-align: left; font-size: 0.9rem; }
      tbody td.date { font-size: 0.9rem; color: var(--muted); }
      tbody td.date::before { content: "z dnia "; }
    }
    .notice { color: var(--muted); }
    footer { margin-top: 40px; color: var(--muted); font-size: 0.9rem; }
    footer a { color: var(--accent); }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Kursy walut NBP</h1>
      <p>Średnie kursy z tabeli A Narodowego Banku Polskiego.
         Ostatnie notowanie: <strong>$last_date</strong>.</p>
    </header>

    <h2>Aktualne kursy</h2>
    <div class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Waluta</th>
            <th class="num">Kurs średni</th>
            <th class="num">Zmiana do poprzedniego notowania</th>
            <th class="num">Data notowania</th>
          </tr>
        </thead>
        <tbody>
          $table_rows
        </tbody>
      </table>
    </div>

    <div class="toolbar">
      <h2>Kursy historyczne</h2>
      <div class="ranges" role="group" aria-label="Zakres wykresów">
        <button type="button" data-months="1" aria-pressed="false">1 mies.</button>
        <button type="button" data-months="3" aria-pressed="false">3 mies.</button>
        <button type="button" data-months="0" aria-pressed="true">Wszystko</button>
      </div>
    </div>
    <noscript><p class="notice">Wykresy wymagają włączonej obsługi JavaScript.</p></noscript>
    <p class="notice" id="chart-error" hidden>Nie udało się załadować biblioteki wykresów.</p>
    <div class="charts">
        $chart_cards
    </div>

    <footer>
      <p>Dane: <a href="$nbp_url">API NBP</a> (tabela A, kursy średnie),
         zakres od $first_date do $last_date.
         Strona generowana automatycznie przez GitHub Actions,
         ostatnio $generated.</p>
      <p>Kod źródłowy i dane w CSV: <a href="$repo_url">$repo_url</a></p>
    </footer>
  </main>

  <script id="rates-data" type="application/json">$data_json</script>
  <script src="$chart_js_url" integrity="$chart_js_sri" crossorigin="anonymous"></script>
  <script>
  (function () {
    var data = JSON.parse(document.getElementById("rates-data").textContent);

    if (typeof Chart === "undefined") {
      document.getElementById("chart-error").hidden = false;
      return;
    }

    var css = getComputedStyle(document.documentElement);
    var textColor = css.getPropertyValue("--muted").trim();
    var gridColor = css.getPropertyValue("--grid").trim();
    var number = new Intl.NumberFormat("pl-PL", {
      minimumFractionDigits: 4, maximumFractionDigits: 4
    });

    function shortDate(iso) {
      var p = iso.split("-");
      return p[2] + "." + p[1];
    }
    function longDate(iso) {
      var p = iso.split("-");
      return p[2] + "." + p[1] + "." + p[0];
    }

    // Pierwszy indeks z datą nie starszą niż "months" miesięcy
    // przed ostatnim notowaniem (0 = cała historia)
    function startIndex(dates, months) {
      if (!months) return 0;
      var p = dates[dates.length - 1].split("-");
      var from = new Date(Date.UTC(+p[0], +p[1] - 1 - months, +p[2]));
      var limit = from.toISOString().slice(0, 10);
      for (var i = 0; i < dates.length; i++) {
        if (dates[i] >= limit) return i;
      }
      return dates.length - 1;
    }

    var charts = {};

    Object.keys(data).forEach(function (code) {
      var s = data[code];
      charts[code] = new Chart(document.getElementById("chart-" + code), {
        type: "line",
        data: {
          labels: [],
          datasets: [{
            label: code + "/PLN",
            data: [],
            borderColor: s.color,
            backgroundColor: s.color + "22",
            borderWidth: 2,
            fill: true,
            pointRadius: 0,
            pointHoverRadius: 4,
            tension: 0.2
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          animation: false,
          interaction: { mode: "index", intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              displayColors: false,
              callbacks: {
                title: function (items) {
                  return longDate(items[0].label);
                },
                label: function (item) {
                  return " " + number.format(item.parsed.y) + " zł";
                }
              }
            }
          },
          scales: {
            x: {
              ticks: {
                color: textColor, maxRotation: 0, autoSkipPadding: 16,
                callback: function (value) {
                  return shortDate(this.getLabelForValue(value));
                }
              },
              grid: { display: false }
            },
            y: {
              ticks: {
                color: textColor,
                callback: function (value) {
                  return value.toFixed(2).replace(".", ",");
                }
              },
              grid: { color: gridColor }
            }
          }
        }
      });
    });

    function showRange(months) {
      Object.keys(data).forEach(function (code) {
        var s = data[code];
        var start = startIndex(s.dates, months);
        var dates = s.dates.slice(start);
        var rates = s.rates.slice(start);
        var chart = charts[code];
        chart.data.labels = dates;
        chart.data.datasets[0].data = rates;
        chart.update();

        var min = Math.min.apply(null, rates);
        var max = Math.max.apply(null, rates);
        var info = document.getElementById("info-" + code);
        info.children[0].textContent =
          longDate(dates[0]) + " – " + longDate(dates[dates.length - 1]);
        info.children[1].textContent =
          "min " + number.format(min) + " · maks " + number.format(max);
      });

      document.querySelectorAll(".ranges button").forEach(function (b) {
        b.setAttribute("aria-pressed", String(+b.dataset.months === months));
      });
    }

    document.querySelectorAll(".ranges button").forEach(function (b) {
      b.addEventListener("click", function () {
        showRange(+b.dataset.months);
      });
    });

    showRange(0);
  })();
  </script>
</body>
</html>
""")


if __name__ == "__main__":
    main()
