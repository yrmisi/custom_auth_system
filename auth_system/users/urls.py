from django.urls import path

from .views import (
    AdminRoleManagementView,
    LoginView,
    LogoutView,
    MockVpnServiceView,
    RegisterView,
    UserProfileView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", UserProfileView.as_view(), name="profile"),
    path(
        "admin/roles/<int:role_id>/",
        AdminRoleManagementView.as_view(),
        name="admin-role-management",
    ),
    path("services/vpn/", MockVpnServiceView.as_view(), name="vpn-service"),
]
