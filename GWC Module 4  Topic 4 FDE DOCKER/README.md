# CALK — Precision Full-Stack Calculator

A zero-dependency, full-stack precision calculator engineered from the **Front-End**, **Back-End**, and **Forward-Deployed Engineering (FDE)** perspectives.

- **Back-End**: Safe recursive-descent expression parser (no `eval`), 60-digit internal `decimal.Decimal` arithmetic (eliminates `0.1 + 0.2 = 0.30000000000000004`), advanced math module ([`backend/advanced.py`](backend/advanced.py)) for multi-curve graphing, calculus, equation solving, matrices, statistics/regression, complex numbers, and number theory, SQLite persistence, and threaded HTTP REST API with structured JSON logs and security headers.
- **Front-End**: Luminous frosted-glass UI with 3 curated themes (**Obsidian Dark**, **Aurora Midnight**, **Ceramic Light**), `Space Grotesk` + `JetBrains Mono` typography, and 6 studio modes: **Standard**, **Scientific** (with physical constants strip), **Graph** (interactive pan/zoom canvas with root markers & crosshair tooltip), **Math Lab** (Calculus + integral SVG chart, Equations, Matrices, Stats + histogram/regression SVG, Complex Argand SVG & Number Theory), **Programmer**, and **Tools** (12 unit categories, Loan/EMI, Compound Interest, Tip & Split, % Change & Date Diff).
- **FDE / Operations**: `/api/health` telemetry endpoint with DB readiness, latency, request/eval/error counters, `X-Request-Id` & `X-Response-Time-Ms` headers, in-app Diagnostics & Precision Self-Test modal, 23 automated unit + HTTP integration tests, one-command Windows/Unix launchers, and Docker/Compose packaging.

## Architecture

```mermaid
flowchart LR
    UI["Frontend (HTML/CSS/ES Modules)"] -->|REST JSON| API["ThreadingHTTPServer (backend/server.py)"]
    UI -.->|Offline Fallback| FB["Safe JS Parser (fallback-engine.js)"]
    API --> ENG["Decimal60 Engine (backend/engine.py)"]
    API --> DB["SQLite WAL Store (backend/storage.py)"]
    API --> MET["Health & Metrics (/api/health)"]
```

## Quick Start

### Windows (PowerShell)
```powershell
.\run.ps1
# Or run tests:
.\run.ps1 -Test
```

### macOS / Linux
```bash
chmod +x run.sh
./run.sh
# Or run tests:
./run.sh --test
```

### Direct Python (zero installs needed)
```bash
python server.py
```

Open **http://127.0.0.1:8080** in your browser.

### Docker
```bash
docker compose up --build -d
```

## REST API Reference

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health, DB status, uptime, request/eval counts, avg latency |
| `POST` | `/api/evaluate` | Evaluate expression (`expression`, `angle_mode`, `precision`, `ans`, `save_history`) |
| `POST` | `/api/programmer` | Base conversion & bitwise ops (`value_a`, `base`, `op`, `value_b`, `word_size`) |
| `GET` | `/api/units` | List supported unit conversion categories and unit keys |
| `POST` | `/api/convert` | Exact unit conversion (`category`, `value`, `from_unit`, `to_unit`) |
| `POST` | `/api/finance` | Financial calculators (`mode`: `loan` \| `compound` \| `tip`, `params`) |
| `GET/POST/DELETE` | `/api/history` | List/search, insert, or clear history tape |
| `PATCH` | `/api/history/:id/pin` | Pin or unpin a history entry |
| `DELETE` | `/api/history/:id` | Delete a single history entry |
| `GET/POST/DELETE` | `/api/memory` | Manage persistent memory register (`MC`, `MR`, `M+`, `M-`, `MS`) |
| `GET/PUT` | `/api/preferences` | Persist UI preferences (`theme`, `mode`, `angle_mode`, `precision`, `sound`) |

## Keyboard Shortcuts

- `0–9`, `.` — Enter digits and decimal point
- `+`, `-`, `*`, `/`, `^` — Operators
- `Enter` / `=` — Evaluate (press again for repeat-equals!)
- `Backspace` — Delete last character
- `Esc` — Clear All (`AC`)
- `(`, `)`, `!`, `%` — Parentheses, factorial, percentage
- `Ctrl+C` / `Ctrl+V` — Copy result / paste expression
- `?` — Open Diagnostics & Shortcuts modal

## Testing

```bash
python -m unittest discover -s tests -v
```
