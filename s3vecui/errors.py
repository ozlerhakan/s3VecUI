class UserError(Exception):
    """Validation problem shown to the user as a toast."""


class NotAuthenticated(Exception):
    pass


class NoProfile(Exception):
    pass
