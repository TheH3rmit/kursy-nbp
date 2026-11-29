# kursy-nbp
Projekt semestralny na przedmiot wprowadzenie do przetwarzania w chmurze

## Cel projektu
Celem projektu jest stworzenie automatycznego systemu
pobierania, przetwarzania i publikowania kursów walut
z API Narodowego Banku Polskiego.

## Skład zespołu
- Jakub - GitHub: @TheH3rmit 
- Marcel - Github: @Marcelinder
- Filip - Github: @filip11990

## Podział obowiązków

#### Jakub – Automatyzacja i przetwarzanie danych
- Konfiguracja repozytorium i GitHub Actions.
- Przygotowanie harmonogramu uruchamiania w dni robocze.
- Implementacja pobierania kursów EUR, USD i GBP z API NBP.
- Walidacja i transformacja pobranych danych.
- Idempotentny zapis kursów do plików CSV.
- Obsługa dni bez tabel kursowych.
- Integracja komponentów projektu.

#### Andrzej – Dane historyczne
- Pobranie historii kursów z co najmniej trzech miesięcy.
- Uzupełnienie plików CSV danymi historycznymi.
- Sprawdzenie poprawności dat i kompletności danych.

#### Marcel – Prezentacja danych
- Generowanie strony HTML z aktualnymi kursami.
- Przygotowanie wykresów historycznych.
- Konfiguracja i publikacja strony przez GitHub Pages.

#### Filip – Dokumentacja i kosztorys
- Przygotowanie dokumentacji potoku danych w README.
- Opis architektury i schematu systemu.
- Wyjaśnienie wyboru harmonogramu UTC.
- Opis odpowiedników rozwiązania w AWS i Azure.
- Przygotowanie szacunkowego kosztorysu miesięcznego.

### Zadania wspólne
- Weryfikacja poprawności działania systemu.
- Przygotowanie prezentacji końcowej.
- Demonstracja działającego projektu.

## Architektura projektu

``` mermaid
flowchart TD
    A["GitHub Actions<br/>Harmonogram / ręcznie"]
    B["Python - pobieranie danych"]
    C["NBP REST API"]
    D["Walidacja i transformacja<br/>Kontrola duplikatów"]
    E[("CSV - historia kursów")]
    F["Generowanie HTML i wykresów"]
    G["Zapis zmian do repozytorium"]
    H["GitHub Pages"]

    A --> B
    B -->|"Żądanie HTTP"| C
    C -->|"Kursy EUR, USD, GBP"| B
    B --> D
    D --> E
    E --> F
    F --> G
    G --> H
```

## Dokumentacja potoku danych (ETL)

Potok danych w projekcie opiera się na modelu ETL
(Extract, Transform, Load), który obejmuje pobieranie,
przetwarzanie oraz zapisywanie danych. Za realizację
tego procesu odpowiada skrypt `skrypty/fetch_rates.py`
napisany w języku Python.

### Extract – pobieranie danych

Źródłem danych jest publiczne API Narodowego Banku
Polskiego (NBP). Skrypt wysyła żądanie HTTP GET
do adresu:

https://api.nbp.pl/api/exchangerates/tables/A/?format=json

API zwraca tabelę średnich kursów walut w formacie JSON.
Projekt wykorzystuje dane dotyczące trzech walut:

- EUR – euro,
- USD – dolar amerykański,
- GBP – funt brytyjski.

Do komunikacji z API wykorzystywana jest standardowa
biblioteka `urllib`, dzięki czemu nie jest konieczne
instalowanie dodatkowych zależności.

### Transform – przetwarzanie danych

Po pobraniu danych skrypt wykonuje następujące operacje:

- Odczyt daty obowiązywania tabeli kursowej.
- Sprawdzenie poprawności formatu daty.
- Wyodrębnienie kursów EUR, USD i GBP.
- Sprawdzenie dostępności wymaganych walut.
- Walidację wartości kursów – muszą być skończonymi
  liczbami większymi od zera.
- Formatowanie kursów do czterech miejsc po przecinku.
- Sortowanie rekordów według daty.

Walidacja ogranicza ryzyko zapisania niepoprawnych
danych w plikach historycznych.

### Load – zapisywanie danych

Przetworzone dane są zapisywane w osobnych plikach CSV
znajdujących się w katalogu `dane/`:

- `eur.csv`
- `usd.csv`
- `gbp.csv`

Każdy rekord zawiera datę obowiązywania kursu
oraz jego wartość w PLN.

Przykładowy format rekordu:

```csv
2026-11-24,4.2500
```

Powyższy rekord przedstawia przykładową wartość,
a nie rzeczywisty kurs NBP.

### Idempotentność procesu

Skrypt wykorzystuje datę jako unikalny klucz rekordu.
Jeżeli kurs z danego dnia znajduje się już w pliku,
jego wartość zostaje zaktualizowana zamiast dodawania
kolejnego wiersza.

Ponowne uruchomienie skryptu dla tych samych danych
nie powoduje powstawania duplikatów. Jeżeli zawartość
pliku nie uległa zmianie, skrypt nie zapisuje go ponownie.

### Obsługa błędów

W przypadku otrzymania odpowiedzi HTTP 404 skrypt
informuje o braku tabeli kursowej i kończy działanie
bez zapisywania nowych danych.

Pozostałe błędy HTTP oraz błędy walidacji powodują
przerwanie wykonywania skryptu.

W dni wolne, gdy API zwraca ostatnią dostępną tabelę,
mechanizm idempotentności zapobiega powielaniu
wcześniej zapisanych rekordów.

### Automatyzacja potoku

Docelowo cały proces ETL będzie uruchamiany
automatycznie przez GitHub Actions, a zapisane dane
będą wykorzystywane do generowania strony internetowej
oraz wykresów historycznych publikowanych przez
GitHub Pages.

Na obecnym etapie istniejący workflow pobiera kurs EUR,
natomiast skrypt Python obsługuje już wszystkie trzy
wymagane waluty.



## Opis architektury systemu

Projekt wykorzystuje architekturę opartą na usługach
platformy GitHub oraz publicznym API Narodowego Banku
Polskiego. Docelowe rozwiązanie nie wymaga utrzymywania
własnego, stale działającego serwera.

### Komponenty systemu

| Komponent | Odpowiedzialność |
|---|---|
| GitHub Actions | Automatyczne uruchamianie potoku danych według harmonogramu lub na żądanie. |
| NBP REST API | Dostarczanie aktualnych kursów walut w formacie JSON. |
| Python | Pobieranie, walidacja i przetwarzanie danych. |
| Pliki CSV | Przechowywanie aktualnych i historycznych kursów walut. |
| Repozytorium GitHub | Przechowywanie kodu źródłowego, danych oraz historii zmian. |
| Generator HTML | Przygotowanie strony z aktualnymi kursami i wykresami historycznymi. |
| GitHub Pages | Publikowanie statycznej strony internetowej. |

### Przepływ danych

Docelowy przepływ danych w systemie przebiega
w następujący sposób:

1. GitHub Actions uruchamia proces zgodnie
   ze zdefiniowanym harmonogramem.
2. Skrypt Python pobiera tabelę kursów z API NBP.
3. Pobrane dane są sprawdzane i przetwarzane.
4. Kursy walut są zapisywane w plikach CSV.
5. Na podstawie zapisanych danych generowana jest
   strona HTML zawierająca kursy oraz wykresy.
6. Zaktualizowane pliki są zapisywane w repozytorium.
7. GitHub Pages udostępnia stronę użytkownikom.

### Uzasadnienie wyboru architektury

Zastosowanie usług GitHub pozwala ograniczyć
złożoność infrastruktury oraz koszty utrzymania
systemu.

Najważniejsze zalety rozwiązania:

- Automatyzacja procesu pobierania danych.
- Brak konieczności utrzymywania własnego serwera.
- Możliwość ręcznego uruchomienia procesu.
- Przechowywanie historii zmian w systemie Git.
- Niewielkie wymagania dotyczące zasobów obliczeniowych.
- Możliwość bezpłatnego hostowania publicznej
  strony statycznej w GitHub Pages.
- Rozdzielenie pobierania, przetwarzania,
  przechowywania i prezentacji danych.

### Ograniczenia architektury

- Zależność od dostępności zewnętrznego API NBP.
- Zależność od dostępności usług platformy GitHub.
- Możliwość opóźnień w wykonywaniu zaplanowanych zadań.
- Ograniczona skalowalność przechowywania danych
  w plikach CSV w porównaniu z bazami danych.
- Brak dynamicznego backendu w GitHub Pages.

Ze względu na niewielką ilość przetwarzanych danych
oraz częstotliwość aktualizacji kursów walut
ograniczenia te są akceptowalne w ramach projektu.

### Charakterystyka rozwiązania chmurowego

System wykorzystuje podejście zbliżone do modelu
serverless, w którym infrastruktura wykonawcza
jest zarządzana przez dostawcę usługi.

Zadania obliczeniowe wykonywane są okresowo przez
GitHub Actions, natomiast dane i strona internetowa
są przechowywane i udostępniane za pomocą usług GitHub.

Pozwala to skoncentrować się na logice aplikacji
zamiast na konfiguracji i administracji serwerami.
