from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from access.models import AccessRule, Action, Resource, Role
from users.models import User, UserToken


class RegistrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_success(self):
        response = self.client.post(
            "/api/register/",
            {
                "email": "newuser@test.com",
                "first_name": "Ivan",
                "last_name": "Petrov",
                "password": "strongpass123",
                "password_confirm": "strongpass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email="newuser@test.com").exists())

    def test_register_password_mismatch(self):
        response = self.client.post(
            "/api/register/",
            {
                "email": "user@test.com",
                "first_name": "Ivan",
                "last_name": "Petrov",
                "password": "pass1",
                "password_confirm": "pass2",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_duplicate_email(self):
        User.objects.create_user(
            email="dup@test.com", first_name="A", last_name="B", password="pass"
        )
        response = self.client.post(
            "/api/register/",
            {
                "email": "dup@test.com",
                "first_name": "C",
                "last_name": "D",
                "password": "pass",
                "password_confirm": "pass",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class LoginTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="login@test.com", first_name="Test", last_name="User", password="pass123"
        )

    def test_login_success(self):
        response = self.client.post(
            "/api/login/",
            {
                "email": "login@test.com",
                "password": "pass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data)
        self.assertTrue(UserToken.objects.filter(user=self.user).exists())

    def test_login_wrong_password(self):
        response = self.client.post(
            "/api/login/",
            {
                "email": "login@test.com",
                "password": "wrongpass",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_nonexistent_user(self):
        response = self.client.post(
            "/api/login/",
            {
                "email": "nobody@test.com",
                "password": "pass",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_login_deactivated_user(self):
        self.user.is_active = False
        self.user.save()
        response = self.client.post(
            "/api/login/",
            {
                "email": "login@test.com",
                "password": "pass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_token_rotation(self):
        """Each login should create a fresh token"""
        old_token = UserToken.objects.create(user=self.user)
        old_key = old_token.key
        response = self.client.post(
            "/api/login/",
            {
                "email": "login@test.com",
                "password": "pass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertNotEqual(response.data["token"], str(old_key))
        self.assertEqual(UserToken.objects.filter(user=self.user).count(), 1)


class LogoutTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="logout@test.com", first_name="Test", last_name="User", password="pass123"
        )
        self.token = UserToken.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_logout_success(self):
        response = self.client.post("/api/logout/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(UserToken.objects.filter(user=self.user).exists())
        # User should still be active
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_logout_without_auth(self):
        self.client.credentials()
        response = self.client.post("/api/logout/")
        # DRF's IsAuthenticated returns 403 for anonymous users by default
        self.assertIn(
            response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]
        )


class ProfileTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            email="profile@test.com",
            first_name="Old",
            last_name="Name",
            password="pass123",
        )
        self.token = UserToken.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_get_profile(self):
        response = self.client.get("/api/profile/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "profile@test.com")

    def test_update_profile(self):
        response = self.client.patch("/api/profile/", {"first_name": "New"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "New")

    def test_soft_delete_profile(self):
        response = self.client.delete("/api/profile/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertFalse(UserToken.objects.filter(user=self.user).exists())

    def test_deleted_user_cannot_login(self):
        self.client.delete("/api/profile/")
        response = self.client.post(
            "/api/login/",
            {
                "email": "profile@test.com",
                "password": "pass123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class RBACTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Use get_or_create to avoid conflicts with seed data migration
        self.read_action, _ = Action.objects.get_or_create(name="read")
        self.create_action, _ = Action.objects.get_or_create(name="create")
        self.delete_action, _ = Action.objects.get_or_create(name="delete")

        self.vpn_resource, _ = Resource.objects.get_or_create(
            name="vpn_configs", defaults={"description": "VPN"}
        )
        self.stats_resource, _ = Resource.objects.get_or_create(
            name="server_stats", defaults={"description": "Stats"}
        )

        # Customer: only read vpn
        self.customer_rule, _ = AccessRule.objects.get_or_create(
            resource=self.vpn_resource, action=self.read_action
        )
        self.customer_role, _ = Role.objects.get_or_create(name="test_customer")
        self.customer_role.access_rules.clear()
        self.customer_role.access_rules.add(self.customer_rule)

        # Create customer user
        self.customer = User.objects.create_user(
            email="customer@test.com",
            first_name="Customer",
            last_name="User",
            password="pass123",
        )
        self.customer.roles.add(self.customer_role)
        self.customer_token = UserToken.objects.create(user=self.customer)

    def _auth_as(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_customer_can_read_vpn(self):
        self._auth_as(self.customer_token)
        response = self.client.get("/api/services/vpn/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_customer_cannot_create_vpn(self):
        self._auth_as(self.customer_token)
        response = self.client.post("/api/services/vpn/", {"name": "new"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_customer_cannot_read_stats(self):
        self._auth_as(self.customer_token)
        response = self.client.get("/api/access/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_access_denied(self):
        self.client.credentials()
        response = self.client.get("/api/services/vpn/")
        self.assertIn(
            response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]
        )

    def test_invalid_token_denied(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token 00000000-0000-0000-0000-000000000000")
        response = self.client.get("/api/services/vpn/")
        # Custom auth raises AuthenticationFailed which maps to 401 or 403
        self.assertIn(
            response.status_code, [status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN]
        )


class AdminRoleManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Use get_or_create
        self.update_action, _ = Action.objects.get_or_create(name="update")
        self.admin_resource, _ = Resource.objects.get_or_create(
            name="admin_panel", defaults={"description": "Admin"}
        )
        self.admin_rule, _ = AccessRule.objects.get_or_create(
            resource=self.admin_resource, action=self.update_action
        )
        self.admin_role, _ = Role.objects.get_or_create(name="test_admin")
        self.admin_role.access_rules.clear()
        self.admin_role.access_rules.add(self.admin_rule)

        # Admin user
        self.admin = User.objects.create_user(
            email="admin@test.com",
            first_name="Admin",
            last_name="User",
            password="adminpass",
        )
        self.admin.roles.add(self.admin_role)
        self.admin_token = UserToken.objects.create(user=self.admin)

        # Non-admin user
        self.user = User.objects.create_user(
            email="regular@test.com",
            first_name="Regular",
            last_name="User",
            password="pass",
        )
        self.regular_token = UserToken.objects.create(user=self.user)

        # Role to manage
        self.target_role, _ = Role.objects.get_or_create(name="target_role")

    def test_admin_can_update_role(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.patch(
            f"/api/admin/roles/{self.target_role.id}/",
            {"name": "updated_role"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.target_role.refresh_from_db()
        self.assertEqual(self.target_role.name, "updated_role")

    def test_non_admin_cannot_update_role(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.regular_token.key}")
        response = self.client.patch(
            f"/api/admin/roles/{self.target_role.id}/",
            {"name": "hacked"},
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_update_nonexistent_role(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.admin_token.key}")
        response = self.client.patch("/api/admin/roles/9999/", {"name": "x"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class AccessControlDashboardTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Use get_or_create
        self.read_action, _ = Action.objects.get_or_create(name="read")
        self.access_resource, _ = Resource.objects.get_or_create(
            name="access_control", defaults={"description": "Access"}
        )
        self.rule, _ = AccessRule.objects.get_or_create(
            resource=self.access_resource, action=self.read_action
        )
        self.role, _ = Role.objects.get_or_create(name="test_viewer")
        self.role.access_rules.clear()
        self.role.access_rules.add(self.rule)

        self.user = User.objects.create_user(
            email="viewer@test.com",
            first_name="Viewer",
            last_name="User",
            password="pass",
        )
        self.user.roles.add(self.role)
        self.token = UserToken.objects.create(user=self.user)

    def test_dashboard_accessible(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.get("/api/access/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("data", response.data)

    def test_dashboard_without_access(self):
        user2 = User.objects.create_user(
            email="noaccess@test.com",
            first_name="No",
            last_name="Access",
            password="pass",
        )
        token2 = UserToken.objects.create(user=user2)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token2.key}")
        response = self.client.get("/api/access/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class UserGetFullNameTests(TestCase):
    def test_full_name_with_middle_name(self):
        user = User(
            email="test@test.com",
            first_name="Ivan",
            last_name="Petrov",
            middle_name="Sergeevich",
        )
        self.assertEqual(user.get_full_name(), "Petrov Ivan Sergeevich")

    def test_full_name_without_middle_name(self):
        user = User(
            email="test@test.com",
            first_name="Ivan",
            last_name="Petrov",
            middle_name="",
        )
        self.assertEqual(user.get_full_name(), "Petrov Ivan")
