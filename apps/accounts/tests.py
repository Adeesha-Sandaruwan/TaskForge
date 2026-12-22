from django.test import TestCase, override_settings
from django.urls import reverse
from apps.accounts.models import User
from apps.workspaces.models import Membership

class AccountFlowTests(TestCase):
    @override_settings(DEBUG=True)
    def test_signup_creates_owner_workspace_and_sends_confirmation(self):
        response = self.client.post(reverse("signup"), {
            "email": "Owner@Example.com", "username": "owner", "workspace_name": "Acme",
            "industry": "Logistics", "password1": "Long-enough-password-498!",
            "password2": "Long-enough-password-498!",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Check your inbox")
        self.assertTrue(response.context["dev_confirmation_url"])
        user = User.objects.get(email="owner@example.com")
        membership = Membership.objects.get(user=user)
        self.assertEqual(membership.role, Membership.Role.OWNER)
        self.assertEqual(membership.workspace.name, "Acme")
        from allauth.account.models import EmailAddress
        self.assertFalse(EmailAddress.objects.get(user=user).verified)
        self.assertContains(response, "Confirm email address")

    def test_allauth_password_reset_uses_taskforge_account_layout(self):
        response = self.client.get(reverse("account_reset_password"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "account-card")
        self.assertNotContains(response, "Menu:")

    def test_dashboard_requires_authentication(self):
        response = self.client.get(reverse("workspace_dashboard"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('workspace_dashboard')}")

    def test_dashboard_only_lists_signed_in_users_workspaces(self):
        user = User.objects.create_user(email="user@example.com", username="user", password="safe-pass-1234")
        self.client.force_login(user)
        response = self.client.get(reverse("workspace_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(response.context["memberships"], [])
