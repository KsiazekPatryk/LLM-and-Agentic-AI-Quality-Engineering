# Projekt 03 — instrukcja krok po kroku

## 1. Cel

W tym projekcie stawiamy się w roli AI Quality Engineera budującego fabrykę danych
testowych. Generator ma stworzyć dane, ale niezależny walidator i referencyjny oracle
mają decydować, czy są one przydatne. Zestaw testowy nie może być oceniany wyłącznie
przez LLM, który go wygenerował.

Wybrana domena to syntetyczna obsługa klienta banku, zgodna z projektem 02.
Nie używamy realnych klientów, rachunków ani systemów bankowych.

## 2. Instalacja

Rozpakuj ZIP i umieść cały folder `03-AI-Synthetic-Test-Data-Factory` obok folderów
01 i 02 w repozytorium. Otwórz folder w IDE i terminalu (Python 3.11 lub 3.12).

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -m "not live"
```

Na Windows aktywacja w PowerShell: `.venv\Scripts\Activate.ps1`.
OpenAI API, plik .env i dostęp do Internetu w trakcie wykonania testów nie są
wymagane. Instalacja bibliotek może wymagać pobrania paczek.

## 3. Poznaj kontrakt oraz oracle

Otwórz `synthetic_data/scenarios.py` i `synthetic_data/models.py`.
Plan zawiera ID, język, klienta, parametry i oczekiwany kod. Faker z ustawionym seedem
generuje bezpieczne wartości. 10 scenariuszy jest realizowanych w 3 językach.
Np. limit 0 jest **prawidłowym negatywnym przypadkiem testowym**,
jeżeli jego oczekiwanym rezultatem jest INVALID_ARGUMENT. Nie myl oczekiwanej
niepoprawności danych biznesowych z wadą rekordu w datasecie.

## 4. Uruchom fabrykę offline

```bash
python -m synthetic_data generate --out reports/offline-demo
```

Sprawdź po kolei plans.jsonl → raw.jsonl → validated.jsonl → quality_report.json.
Zadanie: wygeneruj 90 danych, zmień seed i sprawdź zależność między seedem,
powtarzalnością i pokryciem.

```bash
python -m synthetic_data generate --seed 42 --variants 3 --out reports/offline-90
python -m synthetic_data generate --seed 43 --out reports/seed43
```

## 5. Zasymuluj błąd LLM

```bash
python -m synthetic_data generate --mode mock --out reports/mock-stable
python -m synthetic_data generate --mode mock --mock-profile faulty --out reports/mock-faulty
```

Druga komenda celowo kończy się kodem 2. Zajrzyj do rejected.jsonl i reportu.
Odszukaj brakujący przypadek, duplikat ID, dodatkowe pole, pustą odpowiedź i zmianę
wartości argumentów. Zwróć uwagę, że po nieudanej bramce nie powstają eksporty 01/02.

## 6. Przeczytaj i rozbuduj testy

1. `test_scenarios.py` — parametryzowane testy reguł biznesowych, seed, oracle i golden.
2. `test_validation.py` — uszkodzone rekordy, zmienione fakty, brakujące i powielone ID.
3. `test_providers.py` — kontrakt integracji OpenAI z test doubles, błędy API, limit wywołań.
4. `test_pipeline.py` — e2e procesu generowania i walidowania bez modelu, CLI i raporty.
5. `test_exports.py` — eksporty do poprzednich projektów, loader i backend.

```bash
python -m pytest -m "not live" --cov=synthetic_data --cov-report=term-missing
```

Zadanie: dodaj nowy przypadek negatywny (np. limit typu string). Zaktualizuj
macierz, niezależną regułę, szablony, golden dataset po akceptacji oraz testy.
Samo dopisanie wygenerowanej etykiety do golden nie jest wystarczające.

## 7. Opcjonalne OpenAI

```bash
python -m pip install -r requirements-live.txt
cp .env.example .env
```

W lokalnym .env wpisz OPENAI_API_KEY i OPENAI_MODEL (model obsługujący Structured
Outputs). Nie udostępniaj klucza. Plik .env jest ignorowany przez Git.

```bash
python -m synthetic_data generate --mode live --out reports/live-demo
```

30 przypadków to 4 zapytania. Nie ma domyślnego modelu ani automatycznego trybu live.
Włączenie live wymaga flagi. Do testu integracji z rzeczywistym API ustaw dodatkowo
RUN_LIVE=1 i uruchom `python -m pytest -m live` (jedno zapytanie).
Wyniki modeli mogą się różnić i generować koszty, dlatego nie stosujemy ich
w obowiązkowym pipeline CI. Po live sprawdź treść ręcznie — walidacja słów i liczb
nie dowodzi pełnej zgodności semantycznej lub językowej.

## 8. Ponowna walidacja i golden dataset

```bash
python -m synthetic_data validate --dataset datasets/golden.jsonl --out reports/golden-check
```

Nie nadpisuj golden automatycznie. Golden jest recenzowanym wzorcem;
hash chroni przed przypadkową zmianą. Zmiany powinny być opisane i zaakceptowane
w code review.

## 9. Wykorzystanie w 01/02

W zwalidowanym raporcie znajdziesz project01_dataset.json i project02_dataset.json.
Zaprojektowaliśmy je zgodnie z kontraktami poprzednich projektów.
Możesz porównać schematy czytając `datasets/golden.json` w projektach 01 i 02.
Domyślne mocki w tamtych projektach mają ręcznie zapisane decyzje dla starych ID.
Nowe dane nie są przez nie automatycznie obsługiwane. Można je wykorzystać z live
providerem lub rozszerzyć mock o niezależnie zdefiniowane decyzje. Nie zwracaj w
mocku wprost expected_calls lub expected label — taki test byłby tautologią.

## 10. CI/CD oraz publikacja

Skopiuj `ci/project03.yml` jako `.github/workflows/project03.yml` w **głównym
repozytorium**, nie wewnątrz folderu 03. Workflow testuje offline, generuje raporty
i sprawdza zamierzone odrzucenie faulty mocka.

Z głównego repozytorium:

```bash
git add 03-AI-Synthetic-Test-Data-Factory
git add .github/workflows/project03.yml
git commit -m "Add AI Synthetic Test Data Factory"
git push
```

Przed commitem sprawdź, czy nie dodano .env, .venv, cache lub lokalnych raportów.
W folderze examples są przykładowe wyniki, które można zobaczyć bez uruchamiania.
