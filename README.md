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



## Harmonogram uruchamiania i wybór UTC

Automatyzacja pobierania kursów walut wykorzystuje
mechanizm harmonogramów dostępny w GitHub Actions.
Harmonogram jest definiowany za pomocą składni CRON.

W pliku `.github/workflows/kurs-eur.yml`
zastosowano następującą konfigurację:

```yaml
schedule:
  - cron: '20 12 * * 1-5'
```

### Interpretacja harmonogramu CRON

| Pole | Wartość | Znaczenie |
|---|---|---|
| Minuta | 20 | Dwudziesta minuta godziny |
| Godzina | 12 | Godzina 12:00 UTC |
| Dzień miesiąca | * | Dowolny dzień miesiąca |
| Miesiąc | * | Każdy miesiąc |
| Dzień tygodnia | 1-5 | Od poniedziałku do piątku |

Proces jest zaplanowany na godzinę 12:20 UTC
od poniedziałku do piątku.

### Uzasadnienie wyboru godziny

Narodowy Bank Polski aktualizuje tabelę A średnich
kursów walut w dni robocze pomiędzy godziną 11:45
a 12:15 czasu polskiego.

Wybrana godzina zapewnia zapas czasu pomiędzy
standardowym terminem publikacji tabeli kursowej
a uruchomieniem procesu pobierania danych.

### UTC a czas lokalny w Polsce

GitHub Actions domyślnie interpretuje harmonogramy
w strefie czasowej UTC (Coordinated Universal Time).

W Polsce obowiązują dwie wartości przesunięcia
względem UTC, zależnie od pory roku.

| Okres | Strefa czasowa | Godzina uruchomienia |
|---|---|---|
| Czas zimowy | CET (UTC+1) | 13:20 |
| Czas letni | CEST (UTC+2) | 14:20 |

Zastosowanie stałego harmonogramu UTC pozwala
uniknąć konieczności sezonowej modyfikacji konfiguracji.

W obu przypadkach proces jest zaplanowany po
standardowej godzinie publikacji kursów przez NBP.

### Obsługa dni wolnych

Harmonogram wyklucza soboty i niedziele, ale nie
uwzględnia automatycznie świąt przypadających
w środku tygodnia.

W takie dni API NBP może zwrócić ostatnią dostępną
tabelę kursową.

Docelowy mechanizm idempotentnego zapisu
zaimplementowany w skrypcie `fetch_rates.py`
zapobiega powielaniu wcześniej zapisanych danych.

### Ręczne uruchamianie procesu

Konfiguracja GitHub Actions zawiera również
mechanizm `workflow_dispatch`, który umożliwia
ręczne uruchomienie procesu.

Funkcja ta jest przydatna podczas testowania,
diagnostyki błędów oraz ponownego pobierania danych.

### Ograniczenia harmonogramu

Zaplanowane uruchomienia GitHub Actions mogą
występować z opóźnieniem, między innymi ze względu
na obciążenie infrastruktury dostawcy.

Harmonogram określa planowany moment uruchomienia,
a nie gwarantowany czas rozpoczęcia zadania.

### Źródła

- [NBP – terminy publikacji kursów walut](https://nbp.pl/statystyka-i-sprawozdawczosc/kursy/informacja-o-terminach-publikacji-kursow-walut/)
- [Dokumentacja API NBP](https://api.nbp.pl/)
- [GitHub Actions – Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)
- [GitHub Actions – Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)



## Odpowiednik rozwiązania w AWS

Alternatywną metodą realizacji projektu jest
wykorzystanie usług Amazon Web Services (AWS).
Proponowana architektura opiera się na modelu
serverless, dzięki czemu nie wymaga utrzymywania
dedykowanego serwera.

### Wykorzystywane usługi

| Usługa AWS | Zastosowanie w projekcie |
|---|---|
| Amazon EventBridge Scheduler | Automatyczne uruchamianie potoku danych. |
| AWS Lambda | Pobieranie, walidacja i przetwarzanie kursów walut oraz generowanie HTML. |
| Amazon S3 | Przechowywanie plików CSV, HTML i wykresów. |
| Amazon CloudFront | Udostępnianie strony internetowej użytkownikom przez HTTPS. |
| Amazon CloudWatch | Monitorowanie działania systemu oraz przechowywanie logów. |
| AWS IAM | Zarządzanie uprawnieniami i dostępem do zasobów. |

### Schemat architektury AWS

```mermaid
flowchart TD
    A["Amazon EventBridge Scheduler"]
    B["AWS Lambda - Python"]
    C["NBP REST API"]
    D[("Amazon S3 - CSV")]
    E["Generowanie HTML i wykresów"]
    F[("Amazon S3 - strona WWW")]
    G["Amazon CloudFront"]
    H["Użytkownik"]
    I["Amazon CloudWatch"]
    J["AWS IAM"]

    A --> B
    B <-->|HTTP / JSON| C
    B <-->|Odczyt i zapis| D
    B --> E
    E --> F
    F --> G
    G --> H
    B --> I
    J -.->|Uprawnienia| B
```

### Automatyzacja procesu

Amazon EventBridge Scheduler odpowiada za
uruchamianie funkcji AWS Lambda według ustalonego
harmonogramu.

Odpowiednikiem harmonogramu zastosowanego
w GitHub Actions jest wyrażenie:

```
cron(20 12 ? * MON-FRI *)
```

Przy ustawieniu strefy czasowej UTC funkcja będzie
uruchamiana od poniedziałku do piątku o godzinie
12:20 UTC.

### Przetwarzanie danych

Funkcja AWS Lambda wykonywałaby kod Python
odpowiedzialny za pobieranie kursów EUR, USD i GBP
z publicznego API NBP.

Logika walidacji i transformacji danych mogłaby
pozostać zbliżona do obecnej implementacji.

Konieczne byłoby jednak dostosowanie skryptu
do środowiska AWS Lambda oraz zastąpienie zapisu
do lokalnych plików operacjami odczytu i zapisu
obiektów w Amazon S3.

Do komunikacji z usługami AWS można wykorzystać
bibliotekę Boto3.

### Przechowywanie danych

Amazon S3 pełniłby funkcję magazynu obiektowego
dla plików zawierających historię kursów walut.

Funkcja Lambda pobierałaby istniejące pliki CSV,
aktualizowała ich zawartość z zachowaniem
idempotentności, a następnie zapisywała je
ponownie w magazynie S3.

W Amazon S3 przechowywane byłyby również pliki
HTML oraz wykresy generowane na podstawie danych
historycznych.

### Publikacja strony internetowej

Strona internetowa byłaby udostępniana za pomocą
Amazon CloudFront, wykorzystującego Amazon S3
jako źródło plików statycznych.

Mechanizm Origin Access Control (OAC) pozwoliłby
zachować prywatny dostęp do zasobnika S3,
jednocześnie umożliwiając udostępnianie strony
za pośrednictwem CloudFront.

Odpowiednie ustawienie czasu przechowywania danych
w pamięci podręcznej pozwoliłoby na regularne
udostępnianie aktualnych kursów walut.

### Monitorowanie i bezpieczeństwo

Amazon CloudWatch umożliwiałby analizowanie logów
funkcji Lambda, monitorowanie czasu wykonywania
oraz identyfikowanie błędów.

AWS IAM odpowiadałby za przydzielanie uprawnień
poszczególnym komponentom zgodnie z zasadą
minimalnych uprawnień.

Funkcja Lambda otrzymałaby dostęp wyłącznie
do zasobów niezbędnych do realizacji potoku danych.

### Zalety rozwiązania AWS

- Brak konieczności utrzymywania własnego serwera.
- Automatyczne skalowanie zasobów.
- Rozliczanie wielu usług na podstawie zużycia.
- Rozbudowane mechanizmy monitorowania.
- Możliwość dalszej rozbudowy systemu.
- Rozdzielenie przetwarzania, przechowywania
  i publikowania danych.

### Wady rozwiązania AWS

- Większa złożoność konfiguracji.
- Konieczność posiadania konta AWS.
- Konieczność dostosowania istniejącego kodu.
- Ryzyko naliczenia dodatkowych opłat
  po przekroczeniu bezpłatnych limitów.

Ze względu na niewielką ilość danych oraz niską
częstotliwość uruchamiania potoku proponowane
rozwiązanie powinno charakteryzować się niewielkimi
kosztami eksploatacji.

Architektura AWS stanowi teoretyczną alternatywę
dla rozwiązania opartego na GitHub Actions
i GitHub Pages. Nie jest ona wdrażana w ramach
obecnej implementacji projektu.

### Źródła AWS

- [Amazon EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/what-is-scheduler.html)
- [AWS Lambda](https://aws.amazon.com/lambda/)
- [Amazon S3](https://aws.amazon.com/s3/)
- [Amazon CloudFront](https://aws.amazon.com/cloudfront/)
- [Amazon CloudWatch](https://aws.amazon.com/cloudwatch/)
- [AWS IAM](https://aws.amazon.com/iam/)
- [Dokumentacja harmonogramów AWS](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html)
- [CloudFront Origin Access Control](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)



## Odpowiednik rozwiązania w Microsoft Azure

Kolejną alternatywą dla rozwiązania opartego
na platformie GitHub jest wykorzystanie usług
Microsoft Azure.

Podobnie jak w przypadku AWS proponowana
architektura opiera się na modelu serverless,
umożliwiającym realizację potoku danych bez
konieczności utrzymywania własnego serwera.

### Wykorzystywane usługi

| Usługa Azure | Zastosowanie w projekcie |
|---|---|
| Timer Trigger | Uruchamianie funkcji według harmonogramu. |
| Azure Functions | Pobieranie, walidacja i przetwarzanie kursów oraz generowanie HTML. |
| Azure Blob Storage | Przechowywanie plików CSV, HTML i wykresów. |
| Azure Storage Static Website | Publikowanie statycznej strony internetowej. |
| Azure Monitor i Application Insights | Monitorowanie działania systemu oraz analiza logów. |
| Microsoft Entra ID i Azure RBAC | Zarządzanie tożsamością oraz uprawnieniami. |

### Schemat architektury Azure

```mermaid
flowchart TD
    A["Timer Trigger"]
    B["Azure Functions - Python"]
    C["NBP REST API"]
    D[("Azure Blob Storage - CSV")]
    E["Generowanie HTML i wykresów"]
    F[("Blob Storage - kontener $web")]
    G["Static Website Hosting"]
    H["Użytkownik"]
    I["Azure Monitor / Application Insights"]
    J["Microsoft Entra ID / RBAC"]

    A --> B
    B <-->|HTTP / JSON| C
    B <-->|Odczyt i zapis| D
    B --> E
    E --> F
    F --> G
    G --> H
    B --> I
    J -.->|Uprawnienia| B
```

### Automatyzacja procesu

Azure Functions umożliwia automatyczne uruchamianie
funkcji za pomocą mechanizmu Timer Trigger.

Harmonogram definiowany jest przy użyciu wyrażenia
NCRONTAB, które w odróżnieniu od standardowego CRON
może zawierać dodatkowe pole określające sekundy.

Odpowiednikiem harmonogramu zastosowanego
w GitHub Actions jest następujące wyrażenie:

```
0 20 12 * * MON-FRI
```

Poszczególne pola oznaczają:

- 0 – sekunda,
- 20 – minuta,
- 12 – godzina,
- * – dowolny dzień miesiąca,
- * – dowolny miesiąc,
- MON-FRI – od poniedziałku do piątku.

Przy zastosowaniu domyślnej strefy czasowej UTC
funkcja będzie uruchamiana o godzinie 12:20 UTC
od poniedziałku do piątku.

### Przetwarzanie danych

Azure Functions wykonywałoby kod Python
odpowiedzialny za pobieranie oraz przetwarzanie
kursów EUR, USD i GBP z API NBP.

Istniejąca logika walidacji, transformacji
oraz kontroli duplikatów mogłaby zostać
wykorzystana po odpowiednim dostosowaniu kodu.

Proponowanym planem hostingowym jest Flex Consumption
z wykonywaniem funkcji na żądanie, bez dodatkowych
instancji typu Always Ready.

Rozwiązanie to pozwala ograniczyć zużycie zasobów
w okresach, gdy potok danych nie jest uruchamiany.

### Przechowywanie danych

Azure Blob Storage pełniłby funkcję magazynu
obiektowego przeznaczonego do przechowywania
danych historycznych.

Pliki CSV byłyby przechowywane w prywatnym
kontenerze magazynu.

Funkcja Azure pobierałaby istniejące pliki,
aktualizowała ich zawartość z zachowaniem
idempotentności i zapisywała je ponownie.

Do komunikacji z magazynem danych można
wykorzystać bibliotekę `azure-storage-blob`.

Azure Functions wymaga również konta Azure Storage
do obsługi wewnętrznych mechanizmów działania
środowiska wykonawczego. Zużycie tego magazynu
należy uwzględnić w kosztorysie.

### Publikacja strony internetowej

Azure Storage umożliwia hostowanie statycznych
stron internetowych bez konieczności uruchamiania
dedykowanego serwera WWW.

Po aktywowaniu funkcji Static Website Hosting
tworzony jest specjalny kontener `$web`.

Funkcja Azure zapisywałaby w tym kontenerze
wygenerowaną stronę HTML oraz pliki wykresów.

Strona byłaby dostępna publicznie przez HTTPS
pod adresem udostępnianym przez Azure Storage.

Surowe dane historyczne oraz zasoby wewnętrzne
funkcji pozostawałyby w prywatnych kontenerach.

### Monitorowanie i bezpieczeństwo

Azure Monitor oraz Application Insights
umożliwiałyby monitorowanie działania funkcji,
analizowanie błędów oraz czasu wykonywania
poszczególnych operacji.

Mechanizm Managed Identity pozwalałby funkcji
uwierzytelniać się w usługach Azure bez konieczności
przechowywania kluczy dostępu bezpośrednio w kodzie.

Azure RBAC (Role-Based Access Control) umożliwiałby
przydzielanie uprawnień zgodnie z zasadą
minimalnego dostępu do zasobów.

### Zalety rozwiązania Azure

- Brak konieczności utrzymywania własnego serwera.
- Automatyczne skalowanie zasobów.
- Rozliczanie funkcji na podstawie zużycia.
- Wbudowany mechanizm harmonogramowania.
- Możliwość hostowania strony statycznej
  bezpośrednio w magazynie danych.
- Rozbudowane mechanizmy monitorowania
  oraz zarządzania uprawnieniami.

### Wady rozwiązania Azure

- Większa złożoność konfiguracji niż w GitHub.
- Konieczność posiadania konta Azure.
- Konieczność dostosowania istniejącego kodu.
- Możliwość naliczenia dodatkowych opłat
  za przechowywanie danych, operacje i logi.

Ze względu na niewielką ilość przetwarzanych danych
oraz niską częstotliwość uruchamiania potoku
rozwiązanie powinno charakteryzować się niskimi
kosztami utrzymania.

Architektura Microsoft Azure stanowi teoretyczną
alternatywę dla rozwiązania opartego na GitHub.
Nie jest wdrażana w ramach obecnej implementacji
projektu.

### Źródła Azure

- [Azure Functions](https://learn.microsoft.com/azure/azure-functions/)
- [Timer Trigger](https://learn.microsoft.com/azure/azure-functions/functions-bindings-timer)
- [Flex Consumption](https://learn.microsoft.com/azure/azure-functions/flex-consumption-plan)
- [Azure Blob Storage](https://learn.microsoft.com/azure/storage/blobs/)
- [Static Website Hosting](https://learn.microsoft.com/azure/storage/blobs/storage-blob-static-website)
- [Azure Monitor](https://learn.microsoft.com/azure/azure-monitor/)
- [Managed Identity](https://learn.microsoft.com/azure/azure-functions/manage-connections)
- [Azure RBAC](https://learn.microsoft.com/azure/role-based-access-control/overview)
```
