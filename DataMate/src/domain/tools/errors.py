"""Shared query plan errors."""


class ToolPlanError(ValueError):
    """The requested operation is unsupported or unsafe to answer with this tool."""
