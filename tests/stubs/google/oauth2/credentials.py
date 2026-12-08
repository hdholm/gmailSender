"""Stub of google.oauth2.credentials."""

# Signatures mirror the real library, so some arguments go unused.
# pylint: disable=unused-argument


class Credentials:
    """
    Fake credentials that remember which token file produced them.

    `source` is what lets the multi-user tests prove that --flush used the
    right account's token for each spooled message.
    """

    def __init__(self, source=None, valid=True, expired=False,
                 refresh_token=None):
        self.source = source
        self.valid = valid
        self.expired = expired
        self.refresh_token = refresh_token
        self.refreshed = False

    @classmethod
    def from_authorized_user_file(cls, path, scopes):
        """Credentials tagged with the token file they came from."""
        return cls(source=str(path))

    def refresh(self, request):
        """Always succeeds."""
        self.refreshed = True
        self.valid = True
        self.expired = False

    def to_json(self):
        """An empty token, enough for gmail_insert to save."""
        return "{}"
