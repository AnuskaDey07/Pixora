"""Checking the ID token sent by Google's sign-in button."""
from __future__ import annotations


class InvalidToken(Exception):
    """Forged, expired, or issued for another application."""


class EmailNotVerified(Exception):
    """Google has not confirmed that this person owns the address."""


class Unavailable(Exception):
    """Google's signing keys could not be fetched."""


def verified_email(credential: str, client_id: str) -> str:
    """Return the lower-cased email address proven by the token."""
    # Imported here so that workers, which also load the API package, do not
    # need google-auth installed.
    from google.auth import exceptions as google_exceptions
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    try:
        # Checks the signature, expiry, issuer and that the token is meant for us.
        claims = id_token.verify_oauth2_token(
            credential, google_requests.Request(), client_id, clock_skew_in_seconds=10
        )
    except google_exceptions.TransportError as exc:
        raise Unavailable from exc
    except (ValueError, google_exceptions.GoogleAuthError) as exc:
        raise InvalidToken from exc

    email = (claims.get("email") or "").strip().lower()
    if not email or not claims.get("email_verified"):
        raise EmailNotVerified
    return email
