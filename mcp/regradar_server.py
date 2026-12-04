"""RegRadar MCP server: exposes regradar_core to Claude Desktop and other MCP clients.

Run:  python mcp/regradar_server.py   (stdio transport; Claude Desktop starts it for you)
Every tool calls the same service layer as the Streamlit app, so answers match the app.
"""
import contextlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.append(str(REPO))  # appended (not prepended) so the installed `mcp` package wins over this folder

from mcp.server.fastmcp import FastMCP  # noqa: E402
import regradar_core as rr  # noqa: E402

server = FastMCP("regradar")


def _quiet(fn, *args, **kwargs):
    """MCP talks over stdout, so send any library prints to stderr instead."""
    with contextlib.redirect_stdout(sys.stderr):
        return fn(*args, **kwargs)


def _industry(business: str) -> dict:
    p = _quiet(rr.profile, business)
    return {"naics_code": p["naics_code"], "naics_title": p["naics_title"],
            "confidence": p.get("confidence"),
            "other_candidates": [f"{c['naics_code']} {c['naics_title']}" for c in p.get("candidates", [])[1:]]}


@server.tool()
def find_rules(business: str, level: str = "All", limit: int = 10) -> dict:
    """Federal and Massachusetts rules that apply to a business, ranked by relevance.
    business: plain description, e.g. 'chocolate shop'. level: All, Federal or MA."""
    ind = _industry(business)
    rows = _quiet(rr.match, ind["naics_code"], business, 20)
    rows = [r for r in rows if level == "All" or r.get("level") == level][:limit]
    return {"industry": ind, "rules": [{"citation": r.get("citation"), "title": r.get("title"),
                                        "level": r.get("level"), "agency": r.get("agency"),
                                        "relevance": round(r.get("score") or 0, 3), "url": r.get("url")}
                                       for r in rows]}


@server.tool()
def upcoming_deadlines(business: str, days: int = 60) -> dict:
    """Comment deadlines and effective dates in the next `days` days that matter to a business."""
    ind = _industry(business)
    return {"industry": ind, "days": days, "deadlines": _quiet(rr.rules, ind["naics_code"], days)}


@server.tool()
def compare_neighborhoods(business: str, neighborhoods: list[str]) -> dict:
    """Compare Boston neighborhoods on residents, students, transit stations and food businesses.
    Use list_neighborhoods for valid names. Competition counts come from food licenses."""
    return {"neighborhoods": _quiet(rr.location, business, neighborhoods)}


@server.tool()
def list_neighborhoods() -> list[str]:
    """The 26 Boston neighborhood names RegRadar knows."""
    return _quiet(rr.neighborhoods)


@server.tool()
def regulation_history(citation: str) -> dict:
    """Yearly change history of a CFR regulation, e.g. '21 CFR 117' or '21 CFR 101'."""
    return _quiet(rr.diff, citation)


@server.tool()
def ask_regradar(question: str, business: str = "") -> dict:
    """Ask the RegRadar agent anything (rules, deadlines, data questions). Slow: about 20 s.
    Returns the answer, the route taken, any SQL used and the sources."""
    profile = _quiet(rr.profile, business) if business else None
    r = _quiet(rr.ask, question, profile, "mcp")
    return {"answer": r.get("answer"), "route": r.get("route"), "sql": r.get("sql"),
            "sources": r.get("sources"), "confident": r.get("confident")}


if __name__ == "__main__":
    server.run()
