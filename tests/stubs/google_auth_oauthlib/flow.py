"""Stub of google_auth_oauthlib.flow."""

# Signatures mirror the real library, so some arguments go unused.
# pylint: disable=unused-argument

from google.oauth2.credentials import Credentials


class InstalledAppFlow:
    """
    Stand-in for the interactive OAuth flow.

    run_local_server() returning instantly is itself useful: a test that
    reaches it when it should not have will pass suspiciously fast rather
    than hanging the suite.  test_cli.py asserts the non-interactive guard
    keeps us away from here.
    """

    @classmethod
    def from_client_secrets_file(cls, client_secrets_file, scopes):
        """A flow that needs no client secrets."""
        return cls()

    def run_local_server(self, port=0):
        """Return credentials at once; no browser, no server."""
        return Credentials(source="interactive-flow")
