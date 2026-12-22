from django import forms
from ..models import AIWorkspaceSettings, AIPromptTemplate, KnowledgeDocument

class KnowledgeDocumentForm(forms.ModelForm):
    attachment = forms.FileField(required=False, help_text="UTF-8 .txt, .md, or .csv up to 512 KB")
    class Meta:
        model = KnowledgeDocument
        fields = ["title", "classification", "content", "approved_for_ai"]
        widgets = {"content": forms.Textarea(attrs={"rows": 10})}
    def clean_attachment(self):
        file = self.cleaned_data.get("attachment")
        if file and (file.size > 512 * 1024 or not file.name.lower().endswith((".txt", ".md", ".csv"))):
            raise forms.ValidationError("Choose a UTF-8 text, Markdown, or CSV file up to 512 KB.")
        return file
    def clean(self):
        data = super().clean()
        file = data.get("attachment")
        if file:
            try: extracted = file.read().decode("utf-8-sig")
            except UnicodeDecodeError: self.add_error("attachment", "File must use UTF-8 encoding.")
            else: data["content"] = (data.get("content", "") + "\n\n" + extracted).strip()
        if not data.get("content", "").strip(): self.add_error("content", "Add text or upload a document.")
        return data

class AISettingsForm(forms.ModelForm):
    class Meta:
        model = AIWorkspaceSettings
        fields = ["provider", "model", "enabled", "allow_external_processing", "require_review", "system_instructions"]
        widgets = {"system_instructions": forms.Textarea(attrs={"rows": 5})}

class AIPromptTemplateForm(forms.ModelForm):
    class Meta:
        model = AIPromptTemplate
        fields = ["title", "purpose", "prompt"]
        widgets = {"prompt": forms.Textarea(attrs={"rows": 4})}

