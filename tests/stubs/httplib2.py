"""Stub of the httplib2 surface gmail_insert probes for transient errors."""


class HttpLib2Error(Exception):
    """Base class, as in the real library."""


class ServerNotFoundError(HttpLib2Error):
    """DNS lookup failed."""
