from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django import forms
from apps.automations.models import Workflow
from apps.automations.engine import evaluate
from .models import Environment, Release, Schedule, ReportSchedule, Incident, KPI, RetentionPolicy
from .schedule_review import planned_actions


class ZoneForm(forms.ModelForm):
    def clean_timezone_name(self):
        value = self.cleaned_data["timezone_name"]
        try: ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError): raise forms.ValidationError("Enter a valid timezone such as Asia/Colombo.")
        return value

    def clean_weekday(self):
        value = self.cleaned_data.get("weekday", 0)
        if not 0 <= value <= 6: raise forms.ValidationError("Use 0 for Monday through 6 for Sunday.")
        return value

    def clean_monthday(self):
        value = self.cleaned_data.get("monthday", 1)
        if not 1 <= value <= 31: raise forms.ValidationError("Choose a day from 1 to 31.")
        return value


class ScheduleForm(ZoneForm):
    class Meta:
        model = Schedule
        fields = ["name","release","frequency","local_time","weekday","monthday","timezone_name","payload"]
        widgets = {"local_time": forms.TimeInput(attrs={"type":"time"})}
    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["release"].queryset = Release.objects.filter(environment__workspace=workspace,
            environment__enabled=True, state="active", risk__in=["low","medium"]).select_related("workflow","environment")
        self.fields["release"].label_from_instance = lambda r: f"{r.workflow.name} · {r.environment.name} · v{r.source_version}"
        self.fields["payload"].required = False
        self.fields["payload"].help_text = "JSON object of sample input. Leave blank for an empty object."
        self.workspace = workspace
        self.fields["weekday"].help_text = "Monday = 0, Sunday = 6."
    def clean_payload(self):
        value = self.cleaned_data.get("payload")
        return {} if value is None else value
    def clean(self):
        data = super().clean()
        release, payload = data.get("release"), data.get("payload")
        if release and isinstance(payload, dict):
            try: planned_actions(release, payload, self.workspace)
            except ValueError as exc: self.add_error("payload", str(exc))
        elif release and payload is not None:
            self.add_error("payload", "Enter a JSON object.")
        return data


class ReportForm(ZoneForm):
    class Meta:
        model = ReportSchedule
        fields = ["name","frequency","local_time","weekday","monthday","timezone_name"]
        widgets = {"local_time": forms.TimeInput(attrs={"type":"time"})}


class IncidentForm(forms.ModelForm):
    class Meta:
        model = Incident
        fields = ["title","severity","state","owner","details","resolution"]
    def __init__(self, *args, workspace, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.accounts.models import User
        self.fields["owner"].queryset = User.objects.filter(memberships__workspace=workspace)


class KPIForm(forms.ModelForm):
    class Meta:
        model = KPI
        fields = ["name","department","unit","target","actual","period_end"]
        widgets = {"period_end":forms.DateInput(attrs={"type":"date"})}


class RetentionForm(forms.ModelForm):
    class Meta:
        model = RetentionPolicy
        fields = ["notification_days","report_days","enabled"]
    def clean(self):
        data = super().clean()
        for key in ("notification_days","report_days"):
            if not 30 <= data.get(key, 0) <= 3650:
                self.add_error(key, "Choose between 30 and 3650 days.")
        return data

