from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed, InvalidToken


class JWTAuthMiddleware(BaseMiddleware):
    """
    Authenticate WebSocket connections using the same JWTs issued for HTTP requests.
    Falls back to an anonymous user if authentication fails.
    """

    def __init__(self, inner):
        super().__init__(inner)
        self.jwt_auth = JWTAuthentication()

    async def __call__(self, scope, receive, send):
        scope = dict(scope)
        token = self._extract_token(scope)

        if token:
            try:
                validated_token = self.jwt_auth.get_validated_token(token)
                user = await database_sync_to_async(self.jwt_auth.get_user)(
                    validated_token
                )
                scope["user"] = user
            except (InvalidToken, AuthenticationFailed, KeyError):
                scope["user"] = AnonymousUser()
        else:
            scope.setdefault("user", AnonymousUser())

        return await super().__call__(scope, receive, send)

    @staticmethod
    def _extract_token(scope):
        headers = dict(scope.get("headers", []))

        auth_header = headers.get(b"authorization")
        if auth_header:
            try:
                auth_header = auth_header.decode()
                if auth_header.lower().startswith("bearer "):
                    return auth_header.split(" ", 1)[1].strip()
            except Exception:
                pass

        query_string = scope.get("query_string", b"")
        if query_string:
            try:
                params = parse_qs(query_string.decode())
                for key in ("token", "access", "auth"):
                    if key in params and params[key]:
                        return params[key][0]
            except Exception:
                pass

        return None
