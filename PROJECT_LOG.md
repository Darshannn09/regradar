# RegRadar Project Log

One entry per milestone: date · who · what was done.

## 2026-12-02 · Darshan · Data layer complete
- dbt: 41 models (20 silver + 20 gold + SILVER.COMMENTS), all tests passing, row counts match the original SQL
- Airflow regradar_daily: fetch → validate → bronze → dbt build+test → enrichment → run log; retries ×2, daily 06:00, failure alerts; full run green
- One-time reference loads (NAICS codes, MA regulation PDFs) moved out of the daily schedule
- Enrichment: 1,758 Regulations.gov comments (137 docs), 213 bill diffs (120 bills)
- Governance: masking on SILVER.FOOD_ESTABLISHMENTS.address; demo logins (owner vs analyst); least-privilege REGRADAR_GOVERNANCE role
## Shreya: App, service layer, MCP and DevOps (Nov 30 – Dec 4, 2026)

**Built**
- Rebuilt the project on the new Snowflake trial account; restored the text-to-SQL evaluation results into `APP.TEXT2SQL_EVAL`.
- `regradar_core` service layer connected to real data and the AI layer: profile, match (federal + Massachusetts), ask, rules, location, neighborhoods, cfr_parts / diff, pipeline_status, saved profiles and rules.
- Streamlit app with 6 screens on real data: Dashboard (with Airflow pipeline health), Ask RegRadar, My Rules, Rule-Diff Timeline, Location Advisor, Compliance Brief; custom theme and login page.
- MCP server (`mcp/regradar_server.py`) with 6 tools, tested in Claude Desktop.
- Governance: least-privilege `REGRADAR_GOVERNANCE` role instead of SECURITYADMIN; DEMO_OWNER / DEMO_ANALYST logins and future grants so dbt rebuilds keep access.
- Final README and updated architecture diagram.

**Decisions**
- Show the top 3 industry matches and let the owner choose, because some businesses are genuinely ambiguous (a chocolate shop can be manufacturing or retail).
- Deadlines use three signals (industry tag, search match, sector keywords) with a "Why listed" column, and never fall back to unrelated rules.
- Broad questions ("what should I know", "where should I open") are answered by combining service-layer functions; specific questions go to the agent.
- A ZIP code or business named in a question overrides the sidebar profile.

**Problems found and fixed**
- Unrelated deadlines (aircraft rules for a cafe) → relevance filter; honest "No upcoming deadlines" message.
- Massachusetts rules never ranked → separate MA search; agency read from the regulation text.
- First eCFR snapshot counted as hundreds of changes → treated as the baseline.
- ZIP 02119 answered as Chinatown → ZIP lookup through `DIM_ZIP`.
- Slow screens → cached read-only lookups.

**Testing**
- Tested cafe, chocolate shop, clothing store, matcha shop and cloud-kitchen profiles across all screens; app run on a teammate's laptop; MCP tools tested over stdio and in Claude Desktop.
