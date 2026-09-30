"""Storage-neutral exceptions raised by repository implementations."""


class Conflict(Exception):
    """An item with the same id already exists."""


class PreconditionFailed(Exception):
    """Optimistic concurrency check (ETag) failed."""
