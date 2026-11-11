"""Shared query plan errors."""


class ToolPlanError(ValueError):
    """The requested operation is unsupported or unsafe to answer with this tool."""


class ToolDataError(ToolPlanError):
    """A valid query cannot be answered from its selected source rows."""

    def __init__(self, reason: str, evidence: dict | None = None) -> None:
        super().__init__(reason)
        self.evidence = {"unanswerable_reason": reason, **(evidence or {})}
