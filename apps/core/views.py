import logging

from django.core.cache import cache
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def healthz(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("Health check failed: database is unreachable")
        return JsonResponse({"status": "error"}, status=503)

    try:
        cache.get("healthz")
    except RedisError:
        logger.exception("Health check failed: Redis is unreachable")
        return JsonResponse({"status": "error"}, status=503)

    return JsonResponse({"status": "ok"})
