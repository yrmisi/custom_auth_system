import logging

logger = logging.getLogger("auth_events")


class AuthAuditMiddleware:
    """Логирует информацию о том, кто заходил в систему"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated:
            logger.warning(
                f"User {request.user.email} accessed {request.path} with status {response.status_code}"
            )
        return response
