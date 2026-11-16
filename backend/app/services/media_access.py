import hmac
import time
from pathlib import PurePosixPath

from starlette.datastructures import QueryParams
from starlette.responses import JSONResponse
from starlette.staticfiles import StaticFiles

from app.utils.file_utils import media_signature


class SignedMediaFiles(StaticFiles):
    """Keep streaming/range behavior, require a short-lived read-only capability."""
    async def __call__(self, scope, receive, send):
        from starlette._utils import get_route_path
        path = get_route_path(scope).lstrip('/')
        query = QueryParams(scope.get('query_string', b'').decode('ascii', errors='replace'))
        try:
            expires = int(query.get('expires', '0'))
            parts = PurePosixPath(path).parts
            valid = (expires > time.time() and bool(parts) and '..' not in parts
                     and parts[0] not in {'work', 'temp', 'uploads', 'audio'}
                     and hmac.compare_digest(query.get('signature', ''), media_signature(path, expires)))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            await JSONResponse({'detail': 'Media URL is missing, expired or invalid'}, status_code=403)(scope, receive, send)
            return
        await super().__call__(scope, receive, send)
