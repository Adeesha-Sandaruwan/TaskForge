from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User

class SignupForm(UserCreationForm):
    email = forms.EmailField()
    workspace_name = forms.CharField(max_length=160, label="Company or workspace")
    industry = forms.CharField(max_length=120, required=False)

    class Meta:
        model = User
        fields = ("email", "username", "workspace_name", "industry")

class EmailAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(label="Email address", widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}))
