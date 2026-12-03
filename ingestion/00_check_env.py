"""
RegRadar | 00_check_env.py
Shows which settings are present - never their values - so it is safe to share the output.

  python ingestion/00_check_env.py --compare    (laptop: compares .env with airflow/.env)
  python ingestion/00_check_env.py              (inside Airflow: checks what the container received)
"""
import os, sys, pathlib

NAMES = [
    "SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD", "SNOWFLAKE_ROLE",
    "SNOWFLAKE_WAREHOUSE", "SNOWFLAKE_DATABASE",
    "API_DATA_GOV_KEY", "REGS_API_KEY", "CONGRESS_API_KEY", "LEGISCAN_API_KEY", "CENSUS_API_KEY",
]
ROOT = pathlib.Path(__file__).resolve().parents[1]

if "--compare" in sys.argv:
    from dotenv import dotenv_values
    main_env = dotenv_values(ROOT / ".env")
    airflow_env = dotenv_values(ROOT / "airflow" / ".env")
    for name in NAMES:
        a = "set" if main_env.get(name) else "MISSING"
        b = "set" if airflow_env.get(name) else "MISSING"
        same = "MATCH" if main_env.get(name) == airflow_env.get(name) else "DIFFERENT"
        print(f"{name:22} main:{a:8} airflow:{b:8} {same}")
else:
    for name in NAMES + ["DBT_PROFILES_DIR"]:
        print(f"{name:22} {'set' if os.environ.get(name) else 'MISSING'}")
    try:
        import openpyxl, pypdf  # noqa: F401
        print("libraries OK")
    except ImportError as err:
        print("library missing:", err)