"""RegRadar service layer: the functions the app and the MCP server call.

Every screen and tool imports from here, never from Snowflake directly, so the
AI and data logic can change without touching the UI.
"""
from .api import ask, brief, comments, diff, location, match, profile, rules  # noqa: F401
from .api import neighborhoods, location  # noqa: E402,F401
from .api import cfr_parts, diff  # noqa: E402,F401
from .api import pipeline_status  # noqa: E402,F401
from .api import save_profile, latest_profile, save_rule, unsave_rule, saved_rules  # noqa: E402,F401
from .api import zip_to_neighborhood  # noqa: E402,F401
from .api import competitor_kind  # noqa: E402,F401
