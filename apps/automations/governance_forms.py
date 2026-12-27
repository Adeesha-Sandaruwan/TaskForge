from django import forms
from apps.workspaces.models import Membership
from .models import ApprovalPolicy

class PolicyForm(forms.ModelForm):
    roles=forms.CharField(label="Review steps",help_text="Enter admin or owner for each step, separated by commas.")
    class Meta:
        model=ApprovalPolicy
        fields=["risk_level","amount_threshold","review_team","expiry_hours","escalation_hours","backup_user","active"]
    def __init__(self,*args,workspace,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields["backup_user"].queryset=Membership._meta.get_field("user").remote_field.model.objects.filter(memberships__workspace=workspace,memberships__role__in=["owner","admin"]).distinct()
    def clean_roles(self):
        roles=[r.strip().lower() for r in self.cleaned_data["roles"].split(",") if r.strip()]
        if not 1<=len(roles)<=5 or any(r not in {"admin","owner"} for r in roles): raise forms.ValidationError("Use one to five admin or owner steps.")
        return roles
    def clean(self):
        data=super().clean()
        for field in ("expiry_hours","escalation_hours"):
            if not 1<=int(data.get(field) or 0)<=720: self.add_error(field,"Use 1 to 720 hours.")
        if data.get("amount_threshold") is not None and data["amount_threshold"]<0: self.add_error("amount_threshold","Use a positive amount.")
        return data
    def save(self,commit=True):
        obj=super().save(commit=False);obj.reviewer_roles=self.cleaned_data["roles"];obj.approval_count=len(obj.reviewer_roles)
        if commit: obj.save()
        return obj
