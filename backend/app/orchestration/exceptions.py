class WorkflowCancelled(Exception):
    """Raised when a persisted cancellation is observed between graph nodes."""
