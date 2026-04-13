from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Resource, Role
from .serializers import ResourceSerializer, RoleSerializer


@extend_schema(
    summary="Access Control Dashboard",
    description="Get all roles and their permission rules.",
    responses={200: RoleSerializer(many=True)},
)
class AccessControlDashboardView(APIView):
    """
    Получение общей сводки всех ролей и правил.
    Доступно только тем, у кого в БД есть роль с правом 'read' на 'access_control'.
    """

    resource_name = "access_control"
    serializer_class = RoleSerializer

    def get(self, request: Request):
        roles = Role.objects.all()
        serializer = RoleSerializer(roles, many=True)
        return Response(
            {"system_status": "active", "roles_configured": roles.count(), "data": serializer.data}
        )


@extend_schema(
    summary="Manage Role Rules",
    description="Add or remove access rules from a role.",
    request=OpenApiTypes.OBJECT,
    responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
)
class ManageRoleRulesView(APIView):
    """
    Добавление или удаление конкретных правил у роли.
    """

    resource_name = "access_control"

    def post(self, request: Request, role_id):
        role = get_object_or_404(Role, id=role_id)
        rule_ids = request.data.get("rule_ids", [])  # Список ID правил AccessRule

        if not rule_ids:
            return Response({"error": "Не указаны ID правил"}, status=400)

        role.access_rules.add(*rule_ids)
        return Response({"msg": f"Права для роли {role.name} обновлены"})

    @extend_schema(
        description="Remove an access rule from a role.",
        request=OpenApiTypes.OBJECT,
        parameters=[
            OpenApiParameter(
                name="rule_id",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                description="ID of the rule to remove",
            )
        ],
        responses={200: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
    )
    def delete(self, request: Request, role_id):
        role = get_object_or_404(Role, id=role_id)
        rule_id = request.data.get("rule_id")

        if rule_id:
            role.access_rules.remove(rule_id)
            return Response({"msg": "Правило удалено из роли"})
        return Response({"error": "Укажите rule_id"}, status=400)


class ResourceListView(APIView):
    """
    Просмотр и создание новых ресурсов системы (например, добавили новый функционал VPN).
    """

    # resource_name = "access_control"

    @extend_schema(
        summary="List Resources",
        description="List all system resources.",
        responses={200: ResourceSerializer(many=True)},
    )
    def get(self, request: Request):
        resources = Resource.objects.all()
        serializer = ResourceSerializer(resources, many=True)
        return Response(serializer.data)

    @extend_schema(
        summary="Create Resource",
        description="Create a new system resource.",
        request=ResourceSerializer,
        responses={201: ResourceSerializer},
    )
    def post(self, request: Request):
        name = request.data.get("name")
        if not name:
            return Response({"error": "Имя обязательно"}, status=400)

        res, created = Resource.objects.get_or_create(name=name)
        serializer = ResourceSerializer(res)
        return Response({"data": serializer.data, "created": created}, status=201)
