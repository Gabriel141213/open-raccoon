import hashlib
import hmac
import time

from fastapi import HTTPException, Request, Response

COOKIE = "raccoon_session"
LIFETIME_SECONDS = 30 * 24 * 3600


class CookieAuth:
    """A signed, expiring cookie. No server-side session store: signing out clears the cookie only."""

    def __init__(self, admin_token: str, secure: bool) -> None:
        self._admin_token = admin_token
        self._key = hashlib.sha256(f"open-raccoon-session:{admin_token}".encode()).digest()
        self._secure = secure

    def token_matches(self, candidate: str) -> bool:
        return hmac.compare_digest(candidate.encode(), self._admin_token.encode())

    def issue(self, response: Response) -> None:
        expires = int(time.time()) + LIFETIME_SECONDS
        response.set_cookie(
            COOKIE,
            f"{expires}.{self._sign(expires)}",
            max_age=LIFETIME_SECONDS,
            httponly=True,
            samesite="strict",
            secure=self._secure,
        )

    def clear(self, response: Response) -> None:
        response.delete_cookie(COOKIE, httponly=True, samesite="strict", secure=self._secure)

    def require(self, request: Request) -> None:
        if not self.is_valid(request.cookies.get(COOKIE, "")):
            raise HTTPException(status_code=401, detail="Please sign in")

    def is_valid(self, value: str) -> bool:
        expires_text, _, signature = value.partition(".")
        if not expires_text.isdigit() or int(expires_text) < time.time():
            return False
        return hmac.compare_digest(signature, self._sign(int(expires_text)))

    def _sign(self, expires: int) -> str:
        return hmac.new(self._key, str(expires).encode(), hashlib.sha256).hexdigest()
