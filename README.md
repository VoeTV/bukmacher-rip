# bukmacher-rip

Profesjonalna aplikacja do analizy bukmacherskiej: model ML wylicza prawdopodobieństwo wygranej dla każdego typu, wykrywa **value bets** (kurs > odwrotność prawdopodobieństwa), proponuje **dzienne pewniaki** (confidence ≥ 75%) oraz **kupon AKO** na 1–2 tygodnie z `P(AKO) ≥ 40%` i sugerowanym stake'iem (Kelly Criterion).

> ⚠️ **Disclaimer:** Aplikacja jest narzędziem analitycznym do edukacji i researchu. Hazard wiąże się z ryzykiem utraty środków. Żaden model statystyczny nie gwarantuje zysku. Korzystając z aplikacji, akceptujesz, że odpowiedzialność za decyzje finansowe spoczywa wyłącznie na Tobie.

## ✨ Funkcje

- 📊 **Dashboard**: TOP TYDZIEŃ AKO, dzisiejsze pewniaki, ROI 30/60/90 dni, historia typów, alerty
- 🤖 **Model ML**: GradientBoosting + Poisson goal model na cechach formy, H2H, kontuzji, miejsca
- 💰 **Value bet detector**: porównanie `P(model)` z `1/kurs_średni`
- 🧮 **Optymalizator AKO**: beam-search wybiera 5–8 zdarzeń maksymalizując kurs przy `P(AKO) ≥ 0.40`
- 📈 **Backtesting**: hipotetyczny ROI na ostatnich 30/60/90 dniach
- 🔌 **Integracje danych**: The Odds API (oficjalne), API-Football, opcjonalny scraper OddsPortal
- 🔁 **Auto-refresh**: cron co 1–2h (`scripts/refresh_data.py`)

## 🏗 Architektura

```
backend/   FastAPI + SQLAlchemy + scikit-learn
frontend/  Next.js 14 (App Router) + Tailwind + Recharts
db         PostgreSQL (prod) / SQLite (dev)
```

Pełne drzewo plików znajdziesz w `ARCHITECTURE` na dole tego README.

## 🚀 Szybki start (lokalnie, bez Dockera)

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env             # uzupełnij klucze API
python -m app.db.seed                  # załaduj 500+ przykładowych meczów
python -m app.ml.train                 # wytrenuj model na sample dataset
uvicorn app.main:app --reload          # http://localhost:8000/docs

# 2. Frontend (w drugim terminalu)
cd frontend
npm install
npm run dev                            # http://localhost:3000
```

## 🐳 Uruchomienie z Dockerem

```bash
cp .env.example .env                   # uzupełnij THE_ODDS_API_KEY i API_FOOTBALL_KEY
docker compose up --build
# backend  -> http://localhost:8000
# frontend -> http://localhost:3000
# postgres -> localhost:5432
```

## 🧪 Testy

```bash
cd backend
pytest -v
```

Pokrycie obejmuje: `probability_model`, `value_bets`, `coupon_optimizer`, `stake_kelly`.

## ☁️ Deploy

### Frontend → Cloudflare Pages

```bash
cd frontend
npm run build
# Cloudflare Pages: framework preset = Next.js, build command = `npm run build`,
# build output directory = `.next`. Ustaw NEXT_PUBLIC_API_URL na URL backendu.
```

> Cloudflare Pages obsługuje Next.js SSR przez `@cloudflare/next-on-pages`. Konfigurację adaptera można dodać w razie potrzeby - domyślnie aplikacja używa SSG/ISR i działa na CF Pages "out of the box".

### Backend → Render / Fly.io / AWS ECS

Cloudflare Workers nie obsługuje stateful Pythona z scikit-learn (binarne wheels). Zalecane:

- **Render**: New Web Service → Docker → `backend/Dockerfile`. Dodaj zmienne środowiskowe.
- **Fly.io**: `fly launch` w katalogu `backend/`, użyj naszego Dockerfile.
- **AWS ECS Fargate**: zbuduj obraz `backend/Dockerfile` i wdróż.

PostgreSQL: Neon, Supabase lub Render Postgres.

## ⚙️ Zmienne środowiskowe

Patrz `.env.example`. Najważniejsze:

| Zmienna | Opis |
|---|---|
| `DATABASE_URL` | URL bazy (SQLite lub PostgreSQL) |
| `THE_ODDS_API_KEY` | https://the-odds-api.com (darmowe 500 req/m-c) |
| `API_FOOTBALL_KEY` | https://www.api-football.com |
| `MIN_CONFIDENCE` | Minimalny próg confidence dla typów (default `0.75`) |
| `MIN_AKO_PROBABILITY` | Minimalne `P(AKO)` (default `0.40`) |
| `KELLY_FRACTION` | Mnożnik Kelly Criterion (default `0.25` = ćwierć-Kelly) |

## 📡 API endpoints (skrót)

| Metoda | Ścieżka | Opis |
|---|---|---|
| GET | `/api/health` | health check |
| GET | `/api/tips/today` | dzisiejsze typy z `confidence ≥ 0.75` |
| GET | `/api/tips/weekly-ako?days=14` | sugerowany kupon AKO |
| GET | `/api/tips/{id}` | detale typu (formy, H2H, injuries, P%) |
| GET | `/api/matches?league=...` | mecze w bazie |
| GET | `/api/backtest?days=30` | hipotetyczny ROI |
| POST | `/api/refresh` | wymuś pobranie świeżych kursów |

Pełna dokumentacja Swagger: `http://localhost:8000/docs`.

## 🔬 Algorytm prawdopodobieństwa (skrót)

1. **Feature engineering** (`services/feature_engineering.py`) wyciąga z bazy:
   - forma drużyny (last 5 / last 10 - punkty na mecz, gole, czyste konta)
   - H2H (ostatnie 5 spotkań)
   - home/away performance, dni odpoczynku
   - injuries / suspensions (z API-Football, opcjonalnie)
2. **Probability model** (`ml/probability_model.py`):
   - **Klasyfikator** `GradientBoostingClassifier` (1X2)
   - **Model bramkowy** Poisson na średnich oczekiwanych golach drużyn (`xG_home`, `xG_away`) → BTTS, Over/Under
   - **Kalibracja** Platt scaling (`CalibratedClassifierCV`)
3. **Value bet** = `P(model) * kurs_średni > 1.0` (dodatnia EV).
4. **Optymalizator AKO**: beam-search po typach z `confidence ≥ 0.75`, maksymalizuje iloczyn kursów przy ograniczeniu `iloczyn(P) ≥ 0.40`.
5. **Stake**: ćwierć-Kelly (`f* = (b·p − q) / b`, mnożone przez `KELLY_FRACTION`).

## 📂 Struktura katalogów

```
bukmacher-rip/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        # config, logging
│   │   ├── db/          # session, models, seed
│   │   ├── api/routers/ # tips, matches, backtest, health, refresh
│   │   ├── schemas/     # Pydantic
│   │   ├── services/    # data_sources, value_bets, coupon_optimizer, kelly, backtesting
│   │   └── ml/          # probability_model, train, artifacts
│   ├── tests/
│   ├── data/sample_matches.csv
│   ├── scripts/refresh_data.py
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app/             # App Router
│   ├── components/
│   ├── lib/
│   └── package.json
├── .github/workflows/ci.yml
├── docker-compose.yml
└── .env.example
```

## 🔒 Legalność scraperów

Aplikacja domyślnie używa **The Odds API** (oficjalne, darmowe 500 req/m-c). Pliki `oddsportal.py` i moduły dla Bet365/STS/Betfan są **stubami** - integrację scraperów musisz zaimplementować zgodnie z ToS danych serwisów i lokalnym prawem (RODO, ustawa hazardowa). Autorzy nie ponoszą odpowiedzialności za nadużycia.

## 📝 Licencja

MIT - patrz [LICENSE](LICENSE).
