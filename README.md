# 📡 RegRadar: Regulation and Location Intelligence for Small Businesses

> *"Which rules apply to my business, what's changing, and where should I open?"*

RegRadar helps small business owners in Massachusetts understand the regulations that affect them. A business owner describes their business ("I want to open a cafe near Northeastern"), and RegRadar:

- **Finds the rules that apply,** by matching the business to official industry codes (NAICS) and tagging every federal and state rule with the industries it affects.
- **Explains them in plain English,** with a checklist of what to do and by when, and a citation to the exact regulation.
- **Flags what's changing:** proposed rules open for public comment, upcoming deadlines, and rule text changes over time.
- **Compares locations,** ranking Boston neighborhoods on residents, students, transit, and existing competition for that type of business.

<<<<<<< Updated upstream
   ## 👥 Team

| Name | Role |
|---|---|
| Darshan | Data Engineer|
| Pranjal | System Architecture and AI Engineer |
| Shreya | App and DevOps  |
## Repository layout
| Folder | What goes in it |
=======
Big companies have legal teams to track regulations. A small restaurant, contractor, or shop doesn't. RegRadar is built for them.

> ⚠️ RegRadar is an academic research prototype. It is informational only and is not legal advice.

---

## 🏗️ Architecture

![RegRadar system architecture](docs/images/system_architecture.png)

**Medallion layers in Snowflake (`REGRADAR_DB`):**

| Layer | What it holds | Status |
|---|---|---|
| **Bronze** | Raw records from every source, unchanged, as JSON (`PAYLOAD` VARIANT) with source file and load time | ✅ Built: 13 tables, 69,355 rows |
| **Silver** | Cleaned, typed, deduplicated tables; ID crosswalk across sources; every location assigned to a Boston neighborhood | ✅ Built: 19 tables |
| **Gold** | Kimball star schema (fact constellation): 6 facts, 10 dimensions, 4 bridges | ✅ Built: 20 tables |
| **AI** | Cortex industry tags, summaries, embeddings, search index | 🔜 Planned |
| **App** | User profiles, saved rules, chat and evaluation logs | 🔜 Planned |

---

## 📊 Data sources (all free and public)

| Source | What it provides | Records |
|---|---|---|
| Federal Register API | Final and proposed rules, all agencies, 2023 to today | 17,957 |
| eCFR API | Current rule text and version history for key CFR parts | 6 parts, 1,993 versions |
| Regulations.gov API | Rule documents, dockets, comment deadlines | 4,148 |
| Congress.gov API | Federal bills (118th and 119th Congress) | 39,090 |
| mass.gov | Massachusetts regulations (food code, minimum wage, earned sick time) | 3 |
| LegiScan API | Massachusetts bills | Pending API key |
| Census NAICS | Every US industry code | 2,125 |
| College Scorecard API | Massachusetts colleges, locations, enrollment | 140 |
| Census ACS 5-year (2024) | Residents, age, income by census tract | 235 tracts |
| Census County Business Patterns (2023) | Businesses by ZIP code and industry | 150 |
| MBTA V3 API | Rapid transit stations and lines | 125 |
| Analyze Boston | Neighborhood boundaries; active food establishment licenses | 26; 3,357 |

---

## 🧩 Data model

The gold layer is a **Kimball star schema**, organized as two stars that share conformed dimensions.

- **Regulation star:** `FACT_RULE` (accumulating snapshot), `FACT_CFR_CHANGE` (transaction), `FACT_BILL`
- **Location star:** `FACT_NEIGHBORHOOD_PROFILE` (periodic snapshot), `FACT_BUSINESS_COUNT` (periodic snapshot), `FACT_ESTABLISHMENT` (factless)
- **Shared dimensions:** `DIM_DATE` (role-playing), `DIM_INDUSTRY` (connects both stars), `DIM_JURISDICTION`
- **History:** `DIM_CFR_PART` is SCD Type 2, so RegRadar can answer "what did this rule say on a given date?"
- **Many-to-many:** bridge tables link each rule to its agencies, CFR parts, dockets, and industries

![Gold star schema](docs/images/gold_star_schema.png)

**Why Kimball, not Data Vault:** RegRadar's main job is answering questions quickly for an app and AI agents, from a fixed set of sources. Kimball serves that directly with fewer tables and simpler queries. History is covered by SCD Type 2 dimensions, and traceability by the bronze layer, which keeps every raw record with its source file and load time.

---

## 🛠️ Tech stack

| Area | Tools |
>>>>>>> Stashed changes
|---|---|
| Data collection | Python (`requests`, `pandas`, `pypdf`), Apache Airflow (planned) |
| Storage and compute | Snowflake: internal stages, `COPY INTO`, VARIANT, geospatial (`GEOGRAPHY`, `ST_CONTAINS`) |
| Modeling | SQL (silver and gold), Kimball star schema, dbt (planned) |
| AI | Snowflake Cortex: AI functions, embeddings, Cortex Search, Cortex Analyst (planned) |
| Agents and apps | LangGraph, Streamlit in Snowflake, MCP server (planned) |
| Modeling tools | Navicat (data model diagram) |
| Team | GitHub (pull request workflow), GitHub Actions (planned) |

---

## 📁 Repository structure

```
regradar/
├── ingestion/       Python scripts: fetch each source, validate, load to bronze
├── sql/             Snowflake setup, silver build, gold schema and load, checks
├── airflow/dags/    Scheduled pipeline (planned)
├── dbt/             dbt models and tests (planned)
├── agents/          LangGraph agents (planned)
├── app/             Streamlit app (planned)
├── mcp_servers/     MCP server (planned)
├── docs/images/     Diagrams and screenshots
└── tests/           Tests
```

---

## 🚀 Getting started

**Requirements:** Python 3.13, a Snowflake account, and free API keys from [api.data.gov](https://api.data.gov/signup) and the [Census Bureau](https://api.census.gov/data/key_signup.html).

```powershell
git clone https://github.com/Darshannn09/regradar.git
cd regradar
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1          # Mac: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env               # then fill in your keys
```

**1. Set up Snowflake (once):** run `sql/01_setup.sql` in Snowsight with Run All.

**2. Collect the data:** run the scripts in `ingestion/` in numbered order. Each saves files to `data/` (not committed to GitHub).

**3. Load bronze:**
```powershell
python ingestion/30_load_bronze.py
```

**4. Build silver and gold:** in Snowsight, run `sql/03_silver_build.sql`, `sql/04_gold_schema.sql`, and `sql/05_gold_load.sql`, each with Run All.

---

## 🔍 Data quality findings

- **100 duplicate rules** in the pilot load, because OSHA rules are also listed under the Department of Labor. Removed by `document_number`.
- **ID coverage:** 64% of rules have a RIN, 89% a docket ID, 99.9% a CFR reference. So sources are linked mainly by CFR part and docket ID.
- **93.4% of Regulations.gov documents** match a Federal Register rule through `frDocNum`.
- **8 malformed RINs,** including an OMB control number entered as a RIN.
- **492 CFR references point to a whole title or chapter** (`"part": null`). Found through a silver-to-gold row-count mismatch; excluded from part-level links and counted.
- **Census data cross-checks:** restaurant counts from Census business data and city food licenses agree at about 3 to 1 between Fenway and Jamaica Plain.

---


## 🤖 AI layer

The AI layer turns RegRadar's gold star schema into a plain-English assistant. Data and search stay in Snowflake; text generation runs locally with **Ollama**, because Snowflake Cortex AI functions are blocked on our trial account.

### How a question flows

```mermaid
flowchart LR
    Q[Question] --> R{Router}
    R -->|rules / deadlines / location / comments| P[Profile Matcher<br/>business → NAICS]
    R -->|data| S[Text-to-SQL<br/>docs + samples + retry]
    R -->|changes| D[Version Diff]
    P --> RR[Rule Retriever<br/>hybrid search] --> E[Explainer<br/>cited answer]
    P --> DT[Deadline Tracker]
    P --> LA[Location Advisor]
    P --> CA[Comment Analyst]
    E & S & D & DT & LA & CA --> V{Verifier}
    V -->|confident| A[Answer + SQL + sources]
    V -->|not confident| N["I'm not sure" + reasons]
```

The router uses deterministic keyword rules first and falls back to the LLM only when no rule matches. Every answer goes through the **verifier**, which decides confidence from measurable signals (retrieval similarity, valid citations, numbers present in the SQL result, guarded SQL), not from the model's own judgment.

### Components

| Component | What it does | Code |
|---|---|---|
| Embeddings | 17,957 federal rules (title + abstract) and 197 chunks of the three Massachusetts regulations, embedded with `all-MiniLM-L6-v2` (384 dims) and stored as Snowflake `VECTOR` | `ai_jobs/40_embed_rules.py`, `AI.RULE_CHUNKS` |
| Profile Matcher | Business description → NAICS code, matched against the Census 2022 NAICS Index File (everyday business terms) plus official titles | `ai_jobs/41_embed_naics.py`, `regradar_core/ai/profile.py` |
| Hybrid search | `0.65 × vector similarity + 0.20 × keyword overlap + 0.15 × industry tag relevance`, ranked inside Snowflake with `VECTOR_COSINE_SIMILARITY`; when the industry is known, the industry tags weigh more, and the best Massachusetts rule is always included | `regradar_core/ai/search.py` |
| Rule summaries | Plain-English summary + obligations for 482 rules (industry-tagged federal rules + the 3 Massachusetts regulations), precomputed with `qwen2.5:7b` | `ai_jobs/42_summarize_rules.py`, `AI.RULE_SUMMARIES` |
| Agent | LangGraph graph behind `ask()`: router, profile matcher, specialists, verifier; every question is logged to `APP.CHAT_LOG` | `agents/graph.py` |
| Text-to-SQL | `qwen2.5-coder:7b` with our schema documentation, real sample values, and an execution-feedback loop (Spider 2.0 techniques), plus guards against made-up answers | `agents/sql_tool.py`, `eval/schema_docs.md` |

AI tables are keyed on natural keys (`DOCUMENT_NUMBER`, `NAICS_CODE`), not gold surrogate keys, because gold keys are regenerated on every full refresh. All AI jobs are incremental, so Airflow's enrichment step can run them daily.

### Why these choices

| Choice | Reason |
|---|---|
| Ollama + Qwen2.5 (local) | Cortex is blocked on our trial account; free, private, and the model is a setting (`REGRADAR_LLM_MODEL`, `REGRADAR_SQL_MODEL`) |
| `all-MiniLM-L6-v2` | Small, fast on a laptop, good general-purpose sentence embeddings |
| Search inside Snowflake (`VECTOR`) | Keeps data and retrieval in the warehouse; the `VECTOR` type works on the trial account |
| Hybrid search | Vectors capture meaning, keywords catch exact terms (OSHA, silica), industry tags reuse our Kimball bridge table |
| Precomputed summaries | A 7B model takes seconds per rule, so summaries run once offline and the app reads them instantly |
| Confidence from the verifier, not the model | Small models either over-refuse or answer without sources; measurable checks are more reliable |

### Evaluation

**1. Text-to-SQL (22 questions on the gold schema, `qwen2.5-coder:7b`, execution accuracy)**

| Condition | Accuracy |
|---|---|
| Baseline: table and column names only | 40.9% |
| + schema documentation v1 + sample values + feedback loop | 72.7% |
| + documentation v2 (rules written after analyzing failures) | 90.9% |

Documentation v2 was written after studying failures on these same questions, so 90.9% is optimistic; a fresh question set is the next step.

**2. Rule search (15 queries, 303 judged results)**

| Method | Precision@10 | Hit@3 |
|---|---|---|
| Keyword only | 31.3% | 60.0% |
| Vector only | 42.0% | 100.0% |
| **Hybrid (ours)** | **51.3%** | 86.7% |

Relevance labels were pre-filled by a heuristic, reviewed with an AI assistant against a written criterion, and spot-checked by a team member; only results returned by at least one method were judged (pooling).

**3. Agent (15 questions, run `20261130_205419`)**

| Measure | Result |
|---|---|
| Routing accuracy | 15/15 (100%) |
| Data questions (execution accuracy vs. gold SQL) | 5/5 |
| Rules questions (relevant, cited sources) | 4/4 |
| Grounded answers | 10/11 (90.9%) |
| Honest abstention | 1/2 (the failure is fixed; see below) |
| Median latency | 24.6 s (local 7B model on a laptop) |

Four questions (deadlines, location, changes, comments) depend on service functions that were not yet available at test time and will be re-tested.

### Problems we found and fixed

| Problem | Fix |
|---|---|
| "cafe" matched **CAFE** (Corporate Average Fuel Economy) car rules | Search by the detected industry instead of the ambiguous word |
| A forced industry guess ("World Cup" → Sports Teams) made the agent overconfident | Trust the industry only when the user names a business or the match is confident |
| The model hedged ("sources don't answer") or answered without citations | Confidence decided by the verifier; uncited answers are rebuilt from the sources |
| Massachusetts rules never ranked (no keyword or industry signals) | Search Massachusetts chunks separately and always include the best match |
| The agent invented "minimum wage in 2035 will be $15" with `SELECT 15.00 …` | Reject SQL that reads no table **or** selects only constants; the answer step may say the data doesn't answer |

The last one is the clearest lesson: a guard that only checked the *form* of the query (`FROM` a project table) was bypassed with `SELECT 15.00 … FROM DIM_DATE`; the working guard checks what the query *computes*.

### Run it

```bash
ollama pull qwen2.5:7b && ollama pull qwen2.5-coder:7b
python ai_jobs/40_embed_rules.py          # rule embeddings (incremental)
python ai_jobs/41_embed_naics.py          # NAICS index (needs data/naics/2022_NAICS_Index_File.xlsx)
python ai_jobs/42_summarize_rules.py      # rule summaries (incremental, ~1 h first run)
python -m agents.graph "I want to open a cafe in Fenway. Which rules apply to me?"
python eval/search_eval.py --export       # then label, then --score
python eval/agent_eval.py
```

Requires `.env` with Snowflake settings (`SNOWFLAKE_ROLE=REGRADAR_DEV`; use a programmatic access token as the password for scripts) and the Ollama app running. Answers are general information from public sources, not legal advice.

---

## 📄 License and data attribution

Code is released under the MIT License. Data comes from U.S. federal and Massachusetts government sources. Massachusetts bill data (when added) comes from LegiScan, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
