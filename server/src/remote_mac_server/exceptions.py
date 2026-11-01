class UnauthorizedError(Exception):
    """Raised when a client is not authenticated when accessing an API
    endpoint.
    """


class UnauthorizedPageError(Exception):
    """Raised when a client is not authenticated when accessing a
    webpage.
    """


class ForbiddenError(Exception):
    """Raised when a client does not have permission to a resource."""
