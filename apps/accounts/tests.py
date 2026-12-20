from django.test import TestCase
from django.urls import reverse
from apps.accounts.models import User
from apps.workspaces.models import Membership

class AccountFlowTests(TestCase):
    def test_signup_creates_owner_workspace_and_logs_in(self):
        response = self.client.post(reverse("signup"), {
            "email": "Owner@Example.com", "username": "owner", "workspace_name": "Acme",
            "industry": "Logistics", "password1": "Long-enough-password-498!",
            "password2": "Long-enough-password-498!",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Check your inbox")
        user = User.objects.get(email="owner@example.com")
        membership = Membership.objects.get(user=user)
        self.assertEqual(membership.role, Membership.Role.OWNER)
        self.assertEqual(membership.workspace.name, "Acme")
        from allauth.account.models import EmailAddress
        self.assertFalse(EmailAddress.objects.get(user=user).verified)

    def test_dashboard_requires_authentication(self):
        response = self.client.get(reverse("workspace_dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('workspace_dashboard')}")

    def test_dashboard_only_lists_signed_in_users_workspaces(self):
        user = User.objects.create_user(email="user@example.com", username="user", password="safe-pass-1234")
        self.client.force_login(user)
        response = self.client.get(reverse("workspace_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(response.context["memberships"], [])
