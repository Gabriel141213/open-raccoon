class DomainError(Exception):
    """A request breaks a business rule."""


class InvalidMove(DomainError):
    pass


class WrongWorkToken(DomainError):
    pass


class RunNotActive(DomainError):
    pass


class WrongPhase(DomainError):
    pass
