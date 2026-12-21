import json
from django import forms
from .models import BusinessProcess, ProcessDocument

class BusinessProcessForm(forms.ModelForm):
    systems_text = forms.CharField(required=False, label="Tools and systems", help_text="Separate entries with commas.")
    inputs_text = forms.CharField(required=False, label="Inputs", help_text="Data or documents this process needs.")
    outputs_text = forms.CharField(required=False, label="Outputs", help_text="Results produced by this process.")
    handoffs_text = forms.CharField(required=False, label="Handoffs", help_text="Teams or roles receiving work.")
    policies_text = forms.CharField(required=False, label="Policy references", help_text="Policy or SOP titles, separated by commas.")
    steps_json = forms.CharField(required=False, widget=forms.Textarea(attrs={"rows": 8, "spellcheck": "false"}), label="Current steps (JSON)", help_text='Example: [{"name":"Receive request","owner":"Support","tool":"Inbox"}]')

    class Meta:
        model = BusinessProcess
        fields = ["title", "purpose", "team", "owner", "lifecycle", "risk", "data_classification", "automation_state", "weekly_volume", "cycle_minutes", "manual_minutes", "hourly_cost", "error_rate", "exception_rate", "approval_wait_minutes", "manual_entry_percent", "data_notes", "diagram_source"]
        widgets = {"purpose": forms.Textarea(attrs={"rows": 3}), "data_notes": forms.Textarea(attrs={"rows": 3}), "diagram_source": forms.Textarea(attrs={"rows": 5, "spellcheck": "false"})}

    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace
        self.fields["owner"].queryset = BusinessProcess._meta.get_field("owner").remote_field.model.objects.filter(memberships__workspace=workspace).distinct().order_by("email")
        for field_name, model_field in (("systems_text", "systems"), ("inputs_text", "inputs"), ("outputs_text", "outputs"), ("handoffs_text", "handoffs"), ("policies_text", "policy_references")):
            if self.instance and self.instance.pk:
                self.fields[field_name].initial = ", ".join(getattr(self.instance, model_field) or [])
        if self.instance and self.instance.pk:
            self.fields["steps_json"].initial = json.dumps(self.instance.steps or [], indent=2, ensure_ascii=False)

    def clean_steps_json(self):
        raw = self.cleaned_data.get("steps_json", "").strip()
        if not raw:
            return []
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise forms.ValidationError(f"Steps must be valid JSON (line {exc.lineno}, column {exc.colno}).")
        if not isinstance(value, list) or len(value) > 60:
            raise forms.ValidationError("Steps must be a JSON list with no more than 60 entries.")
        for index, step in enumerate(value, 1):
            if not isinstance(step, dict) or not str(step.get("name", "")).strip():
                raise forms.ValidationError(f"Step {index} needs a name.")
            if len(str(step.get("name", ""))) > 180:
                raise forms.ValidationError(f"Step {index} name is too long.")
        return value


    def clean(self):
        data = super().clean()
        cost = data.get("hourly_cost")
        if cost is not None and cost < 0:
            self.add_error("hourly_cost", "Hourly cost cannot be negative.")
        for field in ("error_rate", "exception_rate"):
            value = data.get(field)
            if value is not None and not 0 <= value <= 100:
                self.add_error(field, "Enter a percentage from 0 to 100.")
        manual = data.get("manual_entry_percent")
        if manual is not None and not 0 <= manual <= 100:
            self.add_error("manual_entry_percent", "Enter a percentage from 0 to 100.")
        if len(data.get("diagram_source", "")) > 12000:
            self.add_error("diagram_source", "Diagram source must be 12,000 characters or less.")
        return data

    def save(self, commit=True):
        obj = super().save(commit=False)
        for form_name, model_name in (("systems_text", "systems"), ("inputs_text", "inputs"), ("outputs_text", "outputs"), ("handoffs_text", "handoffs"), ("policies_text", "policy_references")):
            obj.__setattr__(model_name, [item.strip()[:180] for item in self.cleaned_data.get(form_name, "").split(",") if item.strip()][:50])
        obj.steps = self.cleaned_data.get("steps_json", [])
        if commit:
            obj.save()
            self.save_m2m()
        return obj

class ProcessDocumentForm(forms.ModelForm):
    attachment = forms.FileField(required=False, help_text="Optional .txt, .md, or .csv file up to 512 KB.")
    class Meta:
        model = ProcessDocument
        fields = ["kind", "title", "content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 9})}

    def clean_attachment(self):
        file = self.cleaned_data.get("attachment")
        if file:
            if file.size > 512 * 1024:
                raise forms.ValidationError("Files must be 512 KB or smaller.")
            if not file.name.lower().endswith((".txt", ".md", ".csv")):
                raise forms.ValidationError("Only text, Markdown, and CSV files are supported for document extraction.")
        return file

    def clean(self):
        data = super().clean()
        upload = data.get("attachment")
        if upload:
            try:
                extracted = upload.read().decode("utf-8-sig")
            except UnicodeDecodeError:
                self.add_error("attachment", "File must use UTF-8 text encoding.")
            else:
                data["content"] = (data.get("content", "") + "\n\n" + extracted).strip()
        if not data.get("content", "").strip():
            self.add_error("content", "Add interview notes or upload a text document.")
        return data
