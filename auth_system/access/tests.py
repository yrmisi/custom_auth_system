from access.models import AccessRule, Action, Resource, Role
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from users.models import User, UserToken


class ResourceListViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Use get_or_create to avoid conflicts with seed data
        actions = ["read", "create", "update", "delete", "execute"]
        self.actions = {}
        for name in actions:
            self.actions[name], _ = Action.objects.get_or_create(name=name)

        self.access_resource, _ = Resource.objects.get_or_create(
            name="access_control", defaults={"description": "Access Control Panel"}
        )
        self.rules = []
        for action in self.actions.values():
            rule, _ = AccessRule.objects.get_or_create(resource=self.access_resource, action=action)
            self.rules.append(rule)

        self.role, _ = Role.objects.get_or_create(name="test_admin")
        self.role.access_rules.clear()
        self.role.access_rules.set(self.rules)

        self.user = User.objects.create_user(
            email="admin@test.com",
            first_name="Admin",
            last_name="User",
            password="adminpass",
        )
        self.user.roles.add(self.role)
        self.token = UserToken.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_list_resources(self):
        Resource.objects.create(name="new_resource", description="Test")
        response = self.client.get("/api/access/resources/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [r["name"] for r in response.data]
        self.assertIn("access_control", names)
        self.assertIn("new_resource", names)

    def test_create_resource(self):
        response = self.client.post(
            "/api/access/resources/", {"name": "brand_new_resource"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Resource.objects.filter(name="brand_new_resource").exists())

    def test_create_resource_without_name(self):
        response = self.client.post("/api/access/resources/", {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_create_duplicate_resource(self):
        Resource.objects.create(name="existing", description="")
        response = self.client.post("/api/access/resources/", {"name": "existing"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(response.data["created"])


class ManageRoleRulesViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        actions = ["read", "create", "update", "delete", "execute"]
        self.actions = {}
        for name in actions:
            self.actions[name], _ = Action.objects.get_or_create(name=name)

        self.access_resource, _ = Resource.objects.get_or_create(
            name="access_control", defaults={"description": "Access"}
        )
        self.rules = []
        for action in self.actions.values():
            rule, _ = AccessRule.objects.get_or_create(resource=self.access_resource, action=action)
            self.rules.append(rule)

        self.role, _ = Role.objects.get_or_create(name="test_admin2")
        self.role.access_rules.clear()
        self.role.access_rules.set(self.rules)

        self.user = User.objects.create_user(
            email="admin2@test.com",
            first_name="Admin",
            last_name="User",
            password="adminpass",
        )
        self.user.roles.add(self.role)
        self.token = UserToken.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        # Target role to modify
        self.target_role, _ = Role.objects.get_or_create(name="target_role_2")

    def test_add_rules_to_role(self):
        rule_ids = [self.rules[0].id, self.rules[1].id]
        response = self.client.post(
            f"/api/access/roles/{self.target_role.id}/rules/",
            {"rule_ids": rule_ids},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.target_role.access_rules.count(), 2)

    def test_add_rules_without_ids(self):
        response = self.client.post(
            f"/api/access/roles/{self.target_role.id}/rules/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_remove_rule_from_role(self):
        self.target_role.access_rules.add(self.rules[0])
        response = self.client.delete(
            f"/api/access/roles/{self.target_role.id}/rules/",
            {"rule_id": self.rules[0].id},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.target_role.access_rules.count(), 0)

    def test_remove_rule_without_id(self):
        response = self.client.delete(
            f"/api/access/roles/{self.target_role.id}/rules/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class AccessControlDashboardViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        read_action, _ = Action.objects.get_or_create(name="read")
        access_resource, _ = Resource.objects.get_or_create(
            name="access_control", defaults={"description": "Access"}
        )
        rule, _ = AccessRule.objects.get_or_create(resource=access_resource, action=read_action)
        self.role, _ = Role.objects.get_or_create(name="test_viewer_2")
        self.role.access_rules.clear()
        self.role.access_rules.add(rule)

        self.user = User.objects.create_user(
            email="viewer2@test.com",
            first_name="Viewer",
            last_name="User",
            password="viewerpass",
        )
        self.user.roles.add(self.role)
        self.token = UserToken.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_dashboard_returns_roles_data(self):
        response = self.client.get("/api/access/dashboard/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("system_status", response.data)
        self.assertIn("roles_configured", response.data)
        self.assertIn("data", response.data)
        self.assertGreaterEqual(response.data["roles_configured"], 1)
