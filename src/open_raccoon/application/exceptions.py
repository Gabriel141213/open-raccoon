class ApplicationError(Exception):
    pass


class TaskNotFound(ApplicationError):
    pass


class ConcurrentChange(ApplicationError):
    """Someone else changed the task first. Reading it again and retrying is safe."""


class OpenClawRejected(ApplicationError):
    """OpenClaw did not accept a run."""
