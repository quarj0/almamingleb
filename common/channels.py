import logging
from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
import traceback

logger = logging.getLogger(__name__)

class JWTAuthMiddleware(BaseMiddleware):
    """
    Authenticate WebSocket connections using JWTs.
    Falls back to AnonymousUser if authentication fails.
    Includes detailed debug logs for troubleshooting.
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

        logging.info("🔑 [JWTAuthMiddleware] Extracted token:", token)

        if token:
            try:
                validated_token = jwt_auth.get_validated_token(token)
                user = await database_sync_to_async(jwt_auth.get_user)(validated_token)
                scope["user"] = user
                logger.info(
                    f"✅ [JWTAuthMiddleware] Authenticated user: {user} (id={getattr(user, 'id', None)})"
                )
            except (InvalidToken, AuthenticationFailed, KeyError) as e:
                logger.info("❌ [JWTAuthMiddleware] Token validation failed:", str(e))
                traceback.print_exc()
                scope["user"] = AnonymousUser()
            except Exception as e:
                logger.info("🔥 [JWTAuthMiddleware] Unexpected error:", str(e))
                traceback.print_exc()
                scope["user"] = AnonymousUser()
        else:
            logger.info(
                "⚠️ [JWTAuthMiddleware] No token found in headers or query string."
            )
            scope.setdefault("user", AnonymousUser())

        return await super().__call__(scope, receive, send)

    @staticmethod
    def _extract_token(scope):
        """
        Try to extract JWT token from the 'Authorization' header or query string (?token=...).
        """
        headers = dict(scope.get("headers", []))

        # Try headers first
        auth_header = headers.get(b"authorization")
        if auth_header:
            try:
                auth_header = auth_header.decode()
                if auth_header.lower().startswith("bearer "):
                    token = auth_header.split(" ", 1)[1].strip()
                    logger.info(
                        "📦 [JWTAuthMiddleware] Token found in Authorization header."
                    )
                    return token
            except Exception as e:
                logger.info(
                    "⚠️ [JWTAuthMiddleware] Error decoding authorization header:", str(e)
                )
                traceback.print_exc()

        # Then query string (?token=... or ?access=... or ?auth=...)
        query_string = scope.get("query_string", b"")
        if query_string:
            try:
                params = parse_qs(query_string.decode())
                for key in ("token", "access", "auth"):
                    if key in params and params[key]:
                        logger.info(
                            f"📦 [JWTAuthMiddleware] Token found in query string with key '{key}'."
                        )
                        return params[key][0]
            except Exception as e:
                logger.info("⚠️ [JWTAuthMiddleware] Error parsing query string:", str(e))
                traceback.print_exc()

        return None
