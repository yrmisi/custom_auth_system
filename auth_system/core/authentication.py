from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from users.models import UserToken


class CustomTokenAuthentication(authentication.BaseAuthentication):
    """
    Собственная система идентификации пользователя по UUID токену.
    Ожидает заголовок: Authorization: Token <uuid>
    """

    def authenticate(self, request):
        auth_header = request.META.get("HTTP_AUTHORIZATION")
        if not auth_header:
            return None

        try:
            # Ожидаем формат "Token <uuid>"
            tag, token_key = auth_header.split()
            if tag.lower() != "token":
                return None
        except ValueError:
            return None

        try:
            token = UserToken.objects.select_related("user").get(key=token_key)
        except UserToken.DoesNotExist, ValueError:
            raise exceptions.AuthenticationFailed("Неверный или просроченный токен")

        if not token.user.is_active:
            raise exceptions.AuthenticationFailed("Пользователь деактивирован")

        return (token.user, token)


class CustomTokenScheme(OpenApiAuthenticationExtension):
    """Регистрация схемы аутентификации для drf-spectacular (Swagger)"""

    target_class = "core.authentication.CustomTokenAuthentication"
    name = "TokenAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "header",
            "name": "Authorization",
            "description": 'Формат: "Token <uuid>"',
        }
