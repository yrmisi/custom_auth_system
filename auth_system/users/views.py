from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiTypes, extend_schema
from rest_framework import status, throttling
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from access.models import Role
from access.serializers import RoleSerializer
from users.models import User, UserToken
from users.serializers import RegistrationSerializer, UserProfileSerializer


class LoginThrottle(throttling.AnonRateThrottle):
    rate = "10/minute"


# 1. Взаимодействие с пользователем
@extend_schema(
    summary="Register a new user",
    request=RegistrationSerializer,
    responses={201: OpenApiTypes.OBJECT, 400: OpenApiTypes.OBJECT},
)
class RegisterView(APIView):
    permission_classes = []
    throttle_classes = [LoginThrottle]
    serializer_class = RegistrationSerializer

    def post(self, request: Request):
        serializer = RegistrationSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(
                {"msg": "Успешная регистрация", "email": serializer.data["email"]},
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@extend_schema(
    summary="Login with email and password",
    request=OpenApiTypes.OBJECT,
    responses={200: OpenApiTypes.OBJECT, 401: OpenApiTypes.OBJECT, 403: OpenApiTypes.OBJECT},
)
class LoginView(APIView):
    permission_classes = []
    throttle_classes = [LoginThrottle]

    def post(self, request: Request):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response(
                {"error": "Email и пароль обязательны"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.filter(email=email).first()

        if user and user.check_password(password):
            if not user.is_active:
                return Response({"error": "Аккаунт удален"}, status=status.HTTP_403_FORBIDDEN)
            # Create a fresh token on each login (rotate old one)
            UserToken.objects.filter(user=user).delete()
            token = UserToken.objects.create(user=user)
            return Response(
                {"token": str(token.key), "email": user.email},
                status=status.HTTP_200_OK,
            )
        return Response({"error": "Неверные данные"}, status=status.HTTP_401_UNAUTHORIZED)


@extend_schema(
    summary="Logout",
    description="Invalidate the current authentication token.",
    responses={200: OpenApiTypes.OBJECT},
)
class LogoutView(APIView):
    """Удаление токена без мягкого удаления пользователя"""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request):
        user = request.user
        UserToken.objects.filter(user=user).delete()
        return Response({"msg": "Вы вышли из системы"}, status=status.HTTP_200_OK)


@extend_schema(
    summary="User Profile",
    description="Get, update, or soft-delete the current user's profile.",
    request=UserProfileSerializer,
    responses={
        200: UserProfileSerializer,
        204: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
    },
)
class UserProfileView(APIView):
    """Просмотр, обновление и мягкое удаление профиля"""

    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get(self, request: Request):
        serializer = UserProfileSerializer(request.user)
        return Response(serializer.data)

    def patch(self, request: Request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request: Request):
        """Мягкое удаление"""
        user = request.user
        user.is_active = False
        user.save()
        UserToken.objects.filter(user=user).delete()  # Logout
        return Response({"msg": "Аккаунт деактивирован"}, status=status.HTTP_204_NO_CONTENT)


# 2. Управление правами (Для Админа)
@extend_schema(
    summary="Admin: Update Role",
    description="Update role name or access rules (admin_panel resource required).",
    request=RoleSerializer,
    responses={200: RoleSerializer, 400: OpenApiTypes.OBJECT, 404: OpenApiTypes.OBJECT},
)
class AdminRoleManagementView(APIView):
    resource_name = "admin_panel"  # Проверка прав через RBAC
    serializer_class = RoleSerializer

    def get(self, request: Request, role_id):
        role = get_object_or_404(Role, pk=role_id)
        serializer = RoleSerializer(role)
        return Response(serializer.data)

    def patch(self, request: Request, role_id):
        try:
            role = Role.objects.get(pk=role_id)
        except Role.DoesNotExist:
            return Response({"error": "Роль не найдена"}, status=status.HTTP_404_NOT_FOUND)
        serializer = RoleSerializer(role, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# 3. Mock-объекты (Бизнес-логика)
@extend_schema(
    summary="Mock VPN Service",
    description="List or create VPN service configurations (vpn_configs resource).",
    responses={200: OpenApiTypes.ANY, 201: OpenApiTypes.OBJECT},
)
class MockVpnServiceView(APIView):
    """
    Пример ресурса, доступ к которому определяется правилами в БД.
    Если у роли пользователя нет (resource='vpn_configs', action='read'),
    вернется 403 Forbidden.
    """

    resource_name = "vpn_configs"

    def get(self, request: Request):
        return Response(
            {
                "services": [
                    {"id": 1, "name": "Shadowsocks Tokyo", "status": "active"},
                    {"id": 2, "name": "VLESS Germany", "status": "maintenance"},
                ]
            }
        )

    def post(self, request: Request):
        return Response({"msg": "Конфигурация создана"}, status=status.HTTP_201_CREATED)
