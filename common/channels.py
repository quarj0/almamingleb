from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware


class JWTAuthMiddleware(BaseMiddleware):
    """
    Authenticate WebSocket connections using JWTs.
    Falls back to AnonymousUser if authentication fails.
    """

    def __init__(self, inner):
        super().__init__(inner)

    async def __call__(self, scope, receive, send):
        from django.contrib.auth.models import AnonymousUser
        from rest_framework_simplejwt.authentication import JWTAuthentication
        from rest_framework_simplejwt.exceptions import (
            AuthenticationFailed,
            InvalidToken,
        )

        jwt_auth = JWTAuthentication()
        scope = dict(scope)
        token = self._extract_token(scope)

        if token:
            try:
                validated_token = jwt_auth.get_validated_token(token)
                user = await database_sync_to_async(jwt_auth.get_user)(validated_token)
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
