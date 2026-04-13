from rest_framework import exceptions, permissions
from rest_framework.request import Request


class RBACResourcePermission(permissions.BasePermission):
    """
    Проверка доступа на основе ролей и ресурса.
    В View должен быть прописан атрибутный ресурс: resource_name = 'orders'
    """

    def has_permission(self, request: Request, view):
        # 1. Если пользователь не залогинен (401 через Authentication)
        if not request.user or not request.user.is_authenticated:
            raise exceptions.NotAuthenticated()  # Это вернет 401 вместо 403

        # 2. Получаем имя ресурса из View
        resource_name = getattr(view, "resource_name", None)
        if not resource_name:
            # Если ресурс не указан во View, по умолчанию запрещаем доступ (защита)
            return False

        # 3. Мапим HTTP методы на действия в БД
        method_map = {
            "GET": "read",
            "POST": "create",
            "PUT": "update",
            "PATCH": "update",
            "DELETE": "delete",
        }
        required_action = method_map.get(request.method)

        # 4. Проверяем наличие правила в БД
        # Ищем через связи: User -> Roles -> AccessRules (Action + Resource)
        has_access = request.user.roles.filter(
            access_rules__resource__name=resource_name, access_rules__action__name=required_action
        ).exists()

        if not has_access:
            raise exceptions.PermissionDenied()  # вернет 403

        return True
