from django.urls import path

from .views import AccessControlDashboardView, ManageRoleRulesView, ResourceListView

urlpatterns = [
    path(
        "access/dashboard/",
        AccessControlDashboardView.as_view(),
        name="access-dashboard",
    ),
    path(
        "access/roles/<int:role_id>/rules/",
        ManageRoleRulesView.as_view(),
        name="manage-role-rules",
    ),
    path(
        "access/resources/",
        ResourceListView.as_view(),
        name="resource-list",
    ),
]
