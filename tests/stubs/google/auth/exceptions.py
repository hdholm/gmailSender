"""Stub of google.auth.exceptions."""


class GoogleAuthError(Exception):
    """Base class, as in the real library."""


class RefreshError(GoogleAuthError):
    """A token could not be refreshed."""


class TransportError(GoogleAuthError):
    """A network failure while talking to the auth server."""
