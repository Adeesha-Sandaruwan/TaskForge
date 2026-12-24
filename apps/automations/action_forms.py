from django import forms
from .models import ActionTemplate
class ActionTemplateForm(forms.ModelForm):
 class Meta: model=ActionTemplate;fields=["name","connector_type","schema"]
