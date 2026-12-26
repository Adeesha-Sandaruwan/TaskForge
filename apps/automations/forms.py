import json
from django import forms
from .models import Workflow, Connector

class WorkflowForm(forms.ModelForm):
    definition_text=forms.CharField(widget=forms.Textarea(attrs={"rows":14,"spellcheck":"false"}),help_text='JSON array: [{"type":"trigger|action|condition|branch|loop","name":"..."}]')
    class Meta: model=Workflow; fields=["name","description","risk"]
    def clean_definition_text(self):
        try: data=json.loads(self.cleaned_data["definition_text"])
        except json.JSONDecodeError as exc: raise forms.ValidationError(f"Invalid JSON at line {exc.lineno}.")
        if not isinstance(data,list) or len(data)>100: raise forms.ValidationError("Use a list with at most 100 workflow steps.")
        count=0
        def check(items,depth=0):
            nonlocal count
            if not isinstance(items,list) or depth>5: raise forms.ValidationError("Paths must be lists, up to five levels deep.")
            for item in items:
                count+=1
                if count>100 or not isinstance(item,dict) or item.get("type") not in {"trigger","action","condition","branch","loop","transform","validate","filter"} or not item.get("name"):
                    raise forms.ValidationError("Each step needs a supported type and a name. Use at most 100 steps.")
                for key in ("then","else","body"):
                    if key in item: check(item[key],depth+1)
        check(data)
        return data
class ConnectorForm(forms.ModelForm):
    class Meta: model=Connector; fields=["provider","name","permissions"]
    permissions=forms.CharField(required=False,help_text="Comma-separated requested permission labels")
    def clean_permissions(self): return [x.strip()[:80] for x in self.cleaned_data["permissions"].split(",") if x.strip()][:20]
