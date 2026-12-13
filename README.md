# AgentSphere AI

**Intelligent Multi-Agent Business Simulation & AI Operations Platform**

> **Repository:** `https://github.com/porurisameerkumar2004-glitch/AgentSphere---AI`  
> **Domain:** Artificial Intelligence, Multi-Agent Systems, Machine Learning & Cloud Web Applications  
> **Stack:** Python 3.13 • Flask • Scikit-Learn • Google Gemini • Groq / Grok • SQLite • Firebase Cloud Firestore • Chart.js

---

## Overview

**AgentSphere AI** simulates a virtual organisation led by specialised AI department agents (**CEO, Finance, Marketing, Sales, and Developer**). Instead of testing risky decisions on live company operations, users can run business scenarios, forecast project delays and employee attrition with Machine Learning, analyse finances with Chart.js, chat with an AI assistant grounded in real company data, and sync everything to **Google Firebase Cloud Firestore**.

---

## Contents

- [1. Problem & Objectives](#1-problem--objectives)
- [2. System Architecture](#2-system-architecture)
- [3. Core Modules & Routes](#3-core-modules--routes)
- [4. Multi-Agent Simulation Scenarios](#4-multi-agent-simulation-scenarios)
- [5. Dual Generative AI & Machine Learning](#5-dual-generative-ai--machine-learning)
- [6. Database & Cloud Storage (SQLite + Firebase)](#6-database--cloud-storage-sqlite--firebase)
- [7. Folder Structure](#7-folder-structure)
- [8. Setup & Run Guide](#8-setup--run-guide)
- [9. Presentation Demo Flow](#9-presentation-demo-flow)
- [10. Viva / Panel Q&A](#10-viva--panel-qa)

---

## 1. Problem & Objectives

### Problem Statement
Testing business changes (budget cuts, demand surges, server outages, or new competitors) in a real company is expensive, slow, and risky across departments. Most tools keep financial math, project tracking, HR metrics, and AI chat disconnected.

### Key Objectives
1. **Multi-Agent Simulation:** Coordinate Finance, Developer, Marketing, Sales, and CEO agents across realistic scenarios.
2. **Dual Generative AI:** Integrate **Google Gemini** (primary) and **Groq / xAI Grok** (backup/selectable) across chat, expense insights, simulations, project reviews, and HR analytics.
3. **Predictive Machine Learning:** Forecast project schedule delays (`RandomForestRegressor`) and employee attrition risk (`RandomForestClassifier`).
4. **Hybrid Cloud Persistence:** Store data locally in **SQLite** and mirror every record to **Firebase Cloud Firestore**.
5. **Security:** Protect users with PBKDF2 password hashing, CSRF tokens, HttpOnly session cookies, and user-scoped SQL queries.

---

## 2. System Architecture

```mermaid
flowchart TB
    Browser["Browser UI (HTML / CSS / JS / Chart.js)"] -->|"HTTPS + CSRF"| Flask["Flask Server (app.py)"]

    Flask --> Sim["Simulation Engine (simulation.py + agents.py)"]
    Flask --> Deadline["ML Deadline Predictor (RandomForestRegressor)"]
    Flask --> HR["ML Attrition Scorer (RandomForestClassifier)"]
    Flask --> Expense["Expense Calculator (expense_calculator.py)"]
    Flask --> Chat["AI Business Chatbot (chatbot.py)"]

    Sim & Deadline & HR & Expense & Chat --> AI["Dual AI Router (ai_providers.py)"]
    AI -->|"Primary"| Gemini["Google Gemini (gemini-3.5-flash)"]
    AI -->|"Fallback"| Groq["Groq / Grok (qwen3.8-27b / grok-3)"]

    Flask --> SQLite[("SQLite (agentsphere.db)")]
    Flask --> Firestore[("Firebase Cloud Firestore (agentsphereai-bee00)")]
```

---

## 3. Core Modules & Routes

| Module | Route | What It Does |
|---|---|---|
| **Home & Auth** | `/`, `/register`, `/login`, `/logout` | Account creation, password hashing, session authentication |
| **Dashboard** | `/dashboard` | Aggregate KPIs, project/employee counts, Firebase badge, scenario launcher |
| **Simulations** | `/simulate`, `/history`, `/simulation/<id>` | Multi-agent scenario runs, CEO strategy, AI insights, `/export/csv` |
| **Projects** | `/projects`, `/projects/add` | Starter project seeding, CRUD, ML delay badges, per-project AI review |
| **AI Deadlines** | `/deadline-prediction` | `RandomForestRegressor` delay forecast + Gemini/Groq recovery plan |
| **Employees** | `/employees`, `/employees/add` | Roster & payroll tracking, ML attrition risk, AI HR analysis, benchmarks |
| **Expenses** | `/expenses`, `/api/calculate-expenses` | Exact profit/margin math, category breakdown, Chart.js, AI cost advice |
| **AI Chatbot** | `/chatbot`, `/api/business-chat` | Context-aware Q&A grounded in your live simulations, projects & staff |
| **Settings** | `/settings` | Profile updates, masked Gemini/Grok API keys, Firebase JSON upload & sync |

---

## 4. Multi-Agent Simulation Scenarios

### Virtual Agents
- **Finance Agent:** Controls spending, emergency funds, and reserves.
- **Developer Agent:** Focuses on uptime, incident recovery, and system scaling.
- **Marketing Agent:** Optimises campaigns, positioning, and promotion pacing.
- **Sales Agent:** Targets high-intent leads and customer retention.
- **CEO Agent:** Synthesises departmental outputs into one strategic plan.

### Scenario Financial Outcomes

| Scenario | Budget (₹) | Revenue (₹) | Expenses (₹) | Profit (₹) |
|---|---:|---:|---:|---:|
| **Normal Operation** | 100,000 | 150,000 | 90,000 | 60,000 |
| **Budget Cut** | 75,000 | 140,000 | 78,000 | 62,000 |
| **Demand Surge** | 110,000 | 180,000 | 108,000 | 72,000 |
| **Server Outage** | 100,000 | 110,000 | 102,000 | 8,000 |
| **Competitor Entry** | 100,000 | 125,000 | 92,000 | 33,000 |

---

## 5. Dual Generative AI & Machine Learning

### Dual AI Failover (`modules/ai_providers.py`)
- **Primary:** Google Gemini (`gemini-3.5-flash` → fallback `gemini-3.5-flash-lite`)
- **Backup / Selectable:**
  - `gsk_...` keys → **Groq** (`https://api.groq.com/openai/v1`, `qwen/qwen3.8-27b` → fallback `openai/gpt-oss-120b`)
  - `xai-...` keys → **xAI Grok** (`https://api.x.ai/v1`, `grok-3`)

### Machine Learning Models (`scikit-learn`)
- **Deadline Prediction (`modules/deadline_prediction.py`):**
  - Trained on `datasets/project_history.csv` (20 records, 6 features: `planned_days`, `days_elapsed`, `progress_percent`, `workload_percent`, `team_size`, `complexity_score`).
  - Predicts `delay_days` and assigns **Low** (`< 3d`), **Medium** (`3–6.9d`), or **High** (`>= 7d`) risk.
- **Attrition Prediction (`modules/employee_service.py`):**
  - Trained on `data/employee_data.csv` (500 records, 4 features: `experience`, `satisfaction`, `overtime`, `monthly_income`).
  - Outputs **Low**, **Medium**, or **High** attrition risk + probability %.

---

## 6. Database & Cloud Storage (SQLite + Firebase)

### Local SQLite Tables (`agentsphere.db`)
- `users` — `id`, `name`, `email`, `password_hash`
- `simulations` — `id`, `user_id`, `event`, `event_label`, `budget`, `revenue`, `expenses`, `profit`, `strategy`, `created_at`
- `recommendations` — `id`, `simulation_id`, `agent`, `decision`, `rationale`
- `projects` — `id`, `user_id`, `project_code`, `name`, `status`, `planned_days`, `days_elapsed`, `progress_percent`, `workload_percent`, `team_size`, `complexity_score`, `predicted_delay_days`, `ai_risk_summary`
- `employees` — `id`, `user_id`, `name`, `role`, `department`, `email`, `experience_years`, `satisfaction`, `overtime`, `monthly_salary`, `attrition_risk`
- `expense_records` — `id`, `user_id`, `revenue`, `expenses`, `profit_or_loss`, `profit_margin`, `status`, `notes`, `ai_provider`, `ai_insights`

### Firebase Cloud Firestore (`agentsphereai-bee00`)
- Every user's important records sync to:
  `users/{user_id}/{projects | employees | simulations | expenses}/{record_id}`
- Local SQLite keeps the app working offline; **Settings → Sync All Data Now** pushes all local records to Firestore on demand.

---

## 7. Folder Structure

```text
AgentSphereAI/
├── app.py                        # Flask routes, auth, CSRF & API endpoints
├── config.py                     # .env & Firebase credential helpers
├── database.py                   # SQLite connection, schema & migrations
├── agents.py                     # Finance, Developer, Marketing, Sales, CEO agents
├── simulation.py                 # Scenario simulation runner
├── requirements.txt              # Python dependencies
│
├── modules/
│   ├── ai_providers.py           # Gemini + Groq/Grok dual router
│   ├── business_analytics.py     # Dashboard & chatbot context aggregation
│   ├── chatbot.py                # Prompt assembly & guardrails
│   ├── deadline_prediction.py    # RandomForestRegressor + AI recovery plans
│   ├── employee_service.py       # RandomForestClassifier + AI HR insights
│   ├── expense_calculator.py     # Deterministic finance math + AI advice
│   └── firebase_service.py       # Cloud Firestore sync client
│
├── datasets/
│   └── project_history.csv       # Project delay training & starter data
├── data/
│   ├── employee_data.csv         # Attrition classifier training data
│   └── workforce_data.csv        # Department workforce benchmarks
│
├── static/
│   ├── style.css
│   ├── dashboard.css
│   └── js/
│       ├── charts.js             # Expense calculator & Chart.js rendering
│       ├── chatbot.js            # Async AI chatbot UI logic
│       └── dashboard.js          # Sidebar & layout interactions
│
└── templates/                    # Jinja2 HTML templates
    ├── base.html, index.html, login.html, register.html
    ├── dashboard.html, history.html, simulation_detail.html
    ├── projects.html, deadline_prediction.html, employees.html
    └── expenses.html, chatbot.html, settings.html
```

---

## 8. Setup & Run Guide

### 1. Clone & Install
```powershell
git clone https://github.com/porurisameerkumar2004-glitch/AgentSphere---AI.git
cd AgentSphere---AI
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Configure Keys
Create `.env` (or configure directly inside the app on `/settings`):
```env
SECRET_KEY=your-long-random-secret
GEMINI_API_KEY=your-google-gemini-key
GROK_API_KEY=your-groq-gsk-or-xai-key
```
To enable Firebase Cloud Firestore, download your Firebase Service Account `.json` key from **Firebase Console → Project Settings → Service Accounts** and upload it on `/settings`.

### 3. Start the Server
```powershell
.\.venv\Scripts\python.exe app.py
```
Open `http://127.0.0.1:5000` in your browser.

---

## 9. Presentation Demo Flow

1. **Login & Dashboard (`/dashboard`):** Show live KPIs, Firebase Cloud badge, and quick counts.
2. **Run Simulation (`/simulate`):** Pick *Demand Surge* → show 5 agent recommendations → click **Generate AI Insights**.
3. **Projects & AI Deadlines (`/projects`, `/deadline-prediction`):** Add a project, show ML delay prediction, and run Gemini recovery advice.
4. **Employees (`/employees`):** Click **+ Add Employee**, show automatic attrition risk badge, and run **Analyze Workforce with AI**.
5. **Expense Calculator (`/expenses`):** Enter revenue & category costs → show Chart.js doughnut chart + AI recommendations.
6. **AI Business Chatbot (`/chatbot`):** Ask about total profit, projects, and employees to show real-data grounding.
7. **Firebase Proof (`/settings` + Firebase Console):** Show synced records in Cloud Firestore under `users/{id}/...`.

---

## 10. Viva / Panel Q&A

- **Why use both SQLite and Firebase Firestore?**  
  SQLite provides fast local relational queries and offline reliability, while Firebase Firestore provides free-tier cloud persistence across devices.
- **Why not let the LLM calculate profit and margins?**  
  Python computes exact arithmetic deterministically in `expense_calculator.py`, and Gemini/Groq interprets the verified figures so calculations are never hallucinated.
- **How do you prevent chatbot hallucinations?**  
  `get_chatbot_business_context()` injects only the signed-in user's real SQLite records into the prompt with explicit rules forbidding invented data.
- **How does AI failover work?**  
  If the primary provider (Gemini) fails or hits quota limits, `ai_providers.py` automatically falls back to Groq/Grok (and also supports model fallbacks inside each provider).
- **How are secrets and user data protected?**  
  Passwords use PBKDF2 hashing, all forms and `fetch` APIs enforce CSRF tokens, queries filter by `session["user_id"]`, and `.env` / `firebase-key.json` / `agentsphere.db` are excluded via `.gitignore`.
