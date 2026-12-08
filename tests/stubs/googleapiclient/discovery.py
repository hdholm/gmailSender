"""Stub of googleapiclient.discovery."""

# Signatures mirror the real library (camelCase included), so some
# arguments go unused.
# pylint: disable=unused-argument,invalid-name


class Service:  # pylint: disable=too-few-public-methods
    """Records the credentials it was built from, for per-user assertions."""

    def __init__(self, credentials=None):
        self.credentials = credentials
        self.token_file = getattr(credentials, "source", None)


def build(serviceName=None, version=None, credentials=None, **kwargs):
    """A Service that remembers which credentials built it."""
    return Service(credentials)
