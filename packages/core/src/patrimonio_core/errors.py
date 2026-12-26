class DomainError(ValueError):
    """The request breaks a domain rule; the message is safe to show to the user."""


class NotFoundError(DomainError):
    """The referenced entity does not exist."""
