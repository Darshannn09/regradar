# 📡 RegRadar: Regulation and Location Intelligence for Small Businesses

> *"Which rules apply to my business, what's changing, and where should I open?"*

RegRadar helps small business owners in Massachusetts understand the regulations that affect them. A business owner describes their business ("I want to open a chocolate shop in Roxbury"), and RegRadar:

- **Finds the rules that apply,** by matching the business to official industry codes (NAICS) and searching every federal and Massachusetts rule with hybrid (vector + keyword + industry) search.
- **Explains them in plain English,** with citations to the exact regulation.
- **Flags what's changing:** upcoming comment deadlines and effective dates, and how often a regulation's text has changed over time.
- **Compares locations,** ranking Boston neighborhoods on residents, students, transit, and existing food businesses.

Big companies have legal teams to track regulations. A small restaurant, contractor, or shop doesn't. RegRadar is built for them.

> ⚠️ RegRadar is an academic research prototype. It is informational only and is not legal advice.

---

## 👥 Team

| Name | Role | Owned |
|---|---|---|
| Darshan | Data Engineer | Ingestion, Airflow pipeline, dbt models and tests, enrichment data, masking policy, demo logins |
| Pranjal | System Architecture and AI Engineer | Embeddings, profile matcher, hybrid search, LangGraph agent, text-to-SQL, evaluation |
| Shreya | App and DevOps | `regradar_core` service layer, Streamlit app (6 screens), Snowflake account and RBAC setup, repo workflow, docs |

---

## 🎬 Try it in 1 minute

1. Start the app (see [Getting started](#-getting-started)) and sign in with any name.
2. In the sidebar, type **chocolate shop**, pick **Roxbury**, click **Set profile**, and pick the industry that fits from the top 3 matches.
3. Walk through the screens:

| Screen | What it shows |
|---|---|
| **Dashboard** | Rules that apply, deadlines in the next 60 days, local competition, and the health of the last Airflow pipeline run |
| **Ask RegRadar** | Plain-English questions answered by the LangGraph agent, with the route taken, the SQL used and the sources |
| **My Rules** | Federal + Massachusetts rules ranked by relevance; tick rules to save them to your list in Snowflake |
| **Rule-Diff Timeline** | How often a regulation linked to your rules has changed per year, how many changes were substantive, and the latest changed sections |
| **Location Advisor** | Compare any of Boston's 26 neighborhoods on residents, students, transit stations and food businesses |
| **Compliance Brief** | Rules, deadlines and location facts for your business on one page |

---

## 🏗️ Architecture

![RegRadar system architecture](docs/images/system_architecture.png)

![RegRadar data flow](docs/images/regradar_data_flow.drawio.png)

**Layers in Snowflake (`REGRADAR_DB`):**

| Layer | What it holds | Status |
|---|---|---|
| **Bronze** | Raw records from every source, unchanged, as JSON (`PAYLOAD` VARIANT) with source file and load time | ✅ 14 tables, 86,537 rows |
| **Silver** | Cleaned, typed, deduplicated tables; ID crosswalk across sources; every location assigned to a Boston neighborhood | ✅ 20 dbt models |
| **Gold** | Kimball star schema (fact constellation): 6 facts, 10 dimensions, 4 bridges | ✅ 20 dbt models |
| **AI** | Rule and NAICS embeddings (`VECTOR`), rule summaries, comment themes, bill diffs | ✅ Built |
| **App** | User profiles, saved rules, chat log, pipeline run log, text-to-SQL evaluation results | ✅ Built |

---

## 📊 Data sources (all free and public)

| Source | What it provides | Records |
|---|---|---|
| Federal Register API | Final and proposed rules, all agencies, 2023 to today | 17,957 |
| eCFR API | Rule text and version history for key CFR parts | 6 parts, 1,993 versions |
| Regulations.gov API | Rule documents, dockets, comment deadlines; public comments on open documents | 4,148 documents; 1,758 comments |
| Congress.gov API | Federal bills (118th and 119th Congress); text versions of small-business bills | 39,090 bills; 213 version diffs |
| mass.gov | Massachusetts regulations (food code, minimum wage, earned sick time) | 3 |
| LegiScan API | Massachusetts bills | Loaded by the pipeline |
| Census NAICS | Every US industry code + the NAICS Index File (everyday business terms) | 2,125 codes |
| College Scorecard API | Massachusetts colleges, locations, enrollment | 140 |
| Census ACS 5-year (2024) | Residents, age, income by census tract | 235 tracts |
| Census County Business Patterns (2023) | Businesses by ZIP code and industry | 150 |
| MBTA V3 API | Rapid transit stations and lines | 125 |
| Analyze Boston | Neighborhood boundaries; active food establishment licenses | 26; 3,357 |

---

## ⚙️ Data pipeline and governance

The full data section, with screenshots, is in [docs/README_DATA_SECTION.md](docs/README_DATA_SECTION.md).

**Airflow DAG `regradar_daily`:** fetch → validate → bronze load → `dbt build` + tests → AI enrichment → run log. Scheduled daily at 06:00 with retries and failure alerts. A full run takes about 7 minutes, and every run writes a row to `APP.PIPELINE_RUNS`, which the app's Dashboard reads to show pipeline health.

![Airflow DAG: a green run](docs/images/airflow_green_graph.png)

**dbt:** all 20 silver and 20 gold models build on Snowflake, with 25 data-quality tests (row-count reconciliation between layers, SCD Type 2 validity, bronze payload checks). Row counts match the original SQL build exactly.

**Governance:**

| Control | How |
|---|---|
| Least-privilege roles | `REGRADAR_DEV` (build), `REGRADAR_APP` (owner view), `REGRADAR_ANALYST` (analyst view), `REGRADAR_GOVERNANCE` (create users and roles, apply masking, without full admin rights) |
| Column masking | `SILVER.FOOD_ESTABLISHMENTS.address` is masked for every role except DEV / TRANSFORMER / APP; dbt re-applies the policy on every rebuild |
| Grants that survive rebuilds | `FUTURE TABLES` grants on SILVER and GOLD, so the demo roles keep access after dbt recreates tables |
| Demo logins | `DEMO_OWNER` sees real addresses, `DEMO_ANALYST` sees `*** masked ***` for the same query |

| Owner view | Analyst view |
|---|---|
| ![Owner view](docs/images/masking_owner_view.png) | ![Analyst view](docs/images/masking_analyst_view.png) |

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
| Profile Matcher | Business description → NAICS code (top 3 candidates), matched against the Census 2022 NAICS Index File plus official titles | `ai_jobs/41_embed_naics.py`, `regradar_core/ai/profile.py` |
| Hybrid search | `0.65 × vector similarity + 0.20 × keyword overlap + 0.15 × industry tag relevance`, ranked inside Snowflake with `VECTOR_COSINE_SIMILARITY`; when the industry is known, the industry tags weigh more, and Massachusetts rules are searched separately so they always appear | `regradar_core/ai/search.py` |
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

**1. Text-to-SQL (22 questions on the gold schema, `qwen2.5-coder:7b`, execution accuracy; results in `APP.TEXT2SQL_EVAL`)**

| Condition | Run | Accuracy |
|---|---|---|
| Baseline: table and column names only | both runs | 40.9% |
| + schema documentation v1 + sample values + feedback loop | `20261105_142801` | 72.7% |
| + documentation v2 (rules written after analyzing failures) | `20261106_152438` | 90.9% |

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

At test time, four questions (deadlines, location, changes, comments) depended on service functions that were not yet connected; those functions are now live in `regradar_core`.

### Problems we found and fixed

| Problem | Fix |
|---|---|
| "cafe" matched **CAFE** (Corporate Average Fuel Economy) car rules | Search by the detected industry instead of the ambiguous word |
| A forced industry guess ("World Cup" → Sports Teams) made the agent overconfident | Trust the industry only when the user names a business or the match is confident |
| The model hedged ("sources don't answer") or answered without citations | Confidence decided by the verifier; uncited answers are rebuilt from the sources |
| Massachusetts rules never ranked (no keyword or industry signals) | Search Massachusetts chunks separately and always include the best match |
| The agent invented "minimum wage in 2035 will be $15" with `SELECT 15.00 …` | Reject SQL that reads no table **or** selects only constants; the answer step may say the data doesn't answer |

The last one is the clearest lesson: a guard that only checked the *form* of the query (`FROM` a project table) was bypassed with `SELECT 15.00 … FROM DIM_DATE`; the working guard checks what the query *computes*.

---

## 🖥️ App and service layer

The Streamlit app never queries Snowflake directly. Every screen, the agent and future integrations call one service layer, **`regradar_core`**, so business logic lives in one place:

| Function | Returns | Reads |
|---|---|---|
| `profile(text)` | NAICS code + top 3 candidates | `AI.NAICS_INDEX_EMB` |
| `match(naics, text)` | Federal + MA rules with relevance, level, agency, link | `AI.RULE_CHUNKS`, `SILVER.MA_REGULATIONS` |
| `ask(question, profile)` | Answer, route, SQL, sources | LangGraph agent |
| `rules(naics, days)` | Upcoming comment deadlines and effective dates, with *why listed* | `GOLD.FACT_RULE`, `BRIDGE_RULE_INDUSTRY` |
| `location(industry, hoods)` / `neighborhoods()` | Residents, students, stations, food businesses per neighborhood | `GOLD.FACT_NEIGHBORHOOD_PROFILE`, `DIM_NEIGHBORHOOD` |
| `cfr_parts(naics)` / `diff(citation)` | Change history per regulation, with a summary | `GOLD.FACT_CFR_CHANGE`, `DIM_CFR_PART` |
| `pipeline_status()` | Last Airflow run and last successful run | `APP.PIPELINE_RUNS` |
| `save_profile` / `latest_profile` / `save_rule` / `saved_rules` | The user's saved business and rules | `APP.USER_PROFILES`, `APP.SAVED_RULES` |
| `brief(profile, hood)` | One-page compliance brief | All of the above |

**Design decisions in the app:**

| Decision | Why |
|---|---|
| Show the **top 3 industry matches** and let the owner pick | "Chocolate shop" is genuinely ambiguous in NAICS: making chocolates on site is manufacturing (311352), selling packaged candy is retail (445292). The owner knows; the model can only guess. |
| Deadlines come from **three signals** (industry tag, search match, sector topic keywords), each labeled in a *Why listed* column | Of 113 rules with a deadline in the next year, only 3 carry an industry tag; topic keywords find the FDA food rules a food business actually needs |
| **No unrelated fallback** | Showing aircraft rules to a cafe is worse than an honest "No upcoming deadlines for your business" |
| Competition is labeled **"food businesses"** for non-food profiles | The counts come from Boston food licenses, so they are competitors only for food businesses |
| Rule-Diff treats the **first tracked year as a baseline** | The first eCFR snapshot loads a whole regulation at once, so counting it as "changes" inflates the history |
| Regulations linked to the business's rules are listed first | A chocolate maker sees 21 CFR 117 (food manufacturing practices) before OSHA construction rules |
| Massachusetts agency read from the **regulation text** | The gold tables had no agency for state rules; each regulation's header names it |
| Profiles and saved rules are **written back to Snowflake** | Signing in again restores the user's business; the app is a read-write client, not just a dashboard |

---

## 🔌 MCP server

`mcp/regradar_server.py` exposes RegRadar to Claude Desktop and any other MCP client, using the same `regradar_core` functions as the app:
`find_rules`, `upcoming_deadlines`, `compare_neighborhoods`, `list_neighborhoods`, `regulation_history`, `ask_regradar`.

Add it to Claude Desktop's `claude_desktop_config.json`:
```json
{"mcpServers": {"regradar": {"command": "/path/to/regradar/venv/bin/python",
                             "args": ["/path/to/regradar/mcp/regradar_server.py"]}}}
```
Then ask Claude: *"Using RegRadar, which deadlines in the next 60 days affect a chocolate shop?"*

---

## 🛠️ Tech stack

| Area | Tools |
|---|---|
| Data collection | Python (`requests`, `pandas`, `pypdf`) |
| Orchestration | Apache Airflow (Docker Compose) |
| Storage and compute | Snowflake: internal stages, `COPY INTO`, VARIANT, `VECTOR`, geospatial (`GEOGRAPHY`, `ST_CONTAINS`), masking policies |
| Modeling | dbt (silver and gold models + tests), Kimball star schema, Navicat (diagram) |
| AI | `sentence-transformers` (embeddings), Ollama + Qwen2.5 7B (LLM, text-to-SQL), LangGraph (agent) |
| App | Streamlit (runs locally, because the app calls the local Ollama model) |
| Integrations | MCP server (FastMCP, `mcp<2`) for Claude Desktop |
| Team | GitHub pull-request workflow (branch per task, review before merge) |

---

## 📁 Repository structure

```
regradar/
├── ingestion/       Python scripts: fetch each source, validate, load to bronze
├── sql/             Snowflake setup, silver build, gold schema and load, checks, AI tables
├── airflow/dags/    Scheduled pipeline (regradar_daily)
├── dbt/             Silver and gold models, tests, macros
├── ai_jobs/         Embedding, summary, comment-theme and bill-diff jobs
├── agents/          LangGraph agent and SQL tool
├── regradar_core/   Service layer used by the app and agent (regradar_core/ai: search, profile, LLM)
├── app/             Streamlit app: app.py + views/ (6 screens)
├── eval/            Text-to-SQL, search and agent evaluations, saved results
└── docs/            Data section, diagrams, screenshots
```

---

## 🚀 Getting started

**Requirements:** Python 3.13+, a Snowflake account, the [Ollama](https://ollama.com) app, and free API keys from [api.data.gov](https://api.data.gov/signup) and the [Census Bureau](https://api.census.gov/data/key_signup.html).

```bash
git clone https://github.com/Darshannn09/regradar.git
cd regradar
python3 -m venv venv
source venv/bin/activate               # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                   # then fill in Snowflake settings and API keys
ollama pull qwen2.5:7b && ollama pull qwen2.5-coder:7b
```

**Build the data (once):**
1. Run `sql/01_setup.sql` in Snowsight with Run All (database, warehouse, roles, grants).
2. Run the scripts in `ingestion/` in numbered order, then `python ingestion/30_load_bronze.py`.
3. Build silver and gold with dbt (`cd dbt && dbt build`), or let the Airflow DAG run the whole pipeline.
4. Create the AI tables (`sql/09_ai_tables.sql`) and run the AI jobs (see the AI section's commands below).

**Run the app:**
```bash
streamlit run app/app.py
```
Open http://localhost:8501, sign in with any name, and set a business profile in the sidebar. The Ollama app must be running for **Ask RegRadar**.

**AI jobs and evaluations:**
```bash
python ai_jobs/40_embed_rules.py          # rule embeddings (incremental)
python ai_jobs/41_embed_naics.py          # NAICS index (needs data/naics/2022_NAICS_Index_File.xlsx)
python ai_jobs/42_summarize_rules.py      # rule summaries (incremental, ~1 h first run)
python -m agents.graph "I want to open a cafe in Fenway. Which rules apply to me?"
python eval/search_eval.py --export       # then label, then --score
python eval/agent_eval.py
```

`.env` needs the Snowflake settings (`SNOWFLAKE_ROLE=REGRADAR_DEV`; use a programmatic access token as the password for scripts).

---

## 🔍 Data quality findings

- **100 duplicate rules** in the pilot load, because OSHA rules are also listed under the Department of Labor. Removed by `document_number`.
- **ID coverage:** 64% of rules have a RIN, 89% a docket ID, 99.9% a CFR reference. So sources are linked mainly by CFR part and docket ID.
- **93.4% of Regulations.gov documents** match a Federal Register rule through `frDocNum`.
- **8 malformed RINs,** including an OMB control number entered as a RIN.
- **492 CFR references point to a whole title or chapter** (`"part": null`). Found through a silver-to-gold row-count mismatch; excluded from part-level links and counted.
- **Census data cross-checks:** restaurant counts from Census business data and city food licenses agree at about 3 to 1 between Fenway and Jamaica Plain.
- **Industry tags are sparse and rough:** rules are tagged at only three broad levels (`23` construction, `44-45` retail, `722` food services), and a nuclear reactor design rule is tagged "construction". This is why deadlines also use search matches and topic keywords.
- **The first eCFR version looks like hundreds of changes** (for example, 510 for 29 CFR 1926 in 2016) because the whole regulation is loaded at once; the app treats it as a baseline.

---

## 🚧 Limitations and future work

| Limitation | Future work |
|---|---|
| Competitor counts cover **food** (Boston food licenses), **retail** and **construction** (Census counts by ZIP, approximate); other industries show area facts only | Competitor counts for every industry |
| Only **3 Massachusetts regulations** and a few CFR parts with version history | Ingest more of the CMR and more CFR parts |
| Few rules have **upcoming** deadlines in the data window | Daily pipeline runs keep adding new proposed rules |
| The app signs in with **any name** and uses one service connection | Per-user Snowflake login, so RBAC and masking apply inside the app too |
| Answers take **15–25 s** with a local 7B model | Snowflake Cortex or a hosted model when available |
| The app runs locally | Streamlit in Snowflake for the data-only screens; GitHub Actions CI; Docker image for the MCP server |

---

## 📄 License and data attribution

Code is released under the MIT License. Data comes from U.S. federal and Massachusetts government sources. Massachusetts bill data comes from LegiScan, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
