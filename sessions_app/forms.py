from django import forms

from .models import Session


class SessionForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["qr_expiry_minutes"].initial = 15
        self.fields["late_arrival_minutes"].initial = 10

    class Meta:
        model = Session
        fields = (
            "name",
            "semester",
            "room",
            "duration_minutes",
            "session_date",
            "start_time",
            "qr_expiry_minutes",
            "late_arrival_minutes",
        )
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Session name"}),
            "semester": forms.Select(),
            "room": forms.TextInput(attrs={"placeholder": "Room or lab"}),
            "duration_minutes": forms.NumberInput(attrs={"min": 1}),
            "session_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "qr_expiry_minutes": forms.NumberInput(attrs={"min": 1}),
            "late_arrival_minutes": forms.NumberInput(attrs={"min": 0}),
        }
        labels = {
            "name": "Session name",
            "semester": "Semester",
            "room": "Room",
            "duration_minutes": "Duration (minutes)",
            "session_date": "Session date",
            "start_time": "Start time",
            "qr_expiry_minutes": "QR expiry (minutes)",
            "late_arrival_minutes": "Late window (minutes)",
        }
        help_texts = {
            "semester": "Choose the semester this session belongs to.",
        }

    def clean(self):
        cleaned_data = super().clean()
        duration = cleaned_data.get("duration_minutes") or 0
        qr_expiry = cleaned_data.get("qr_expiry_minutes") or 0
        late_limit = cleaned_data.get("late_arrival_minutes") or 0

        if qr_expiry and duration and qr_expiry > duration:
            self.add_error("qr_expiry_minutes", "QR expiry cannot exceed the session duration.")
        if late_limit and duration and late_limit > duration:
            self.add_error("late_arrival_minutes", "Late arrival limit cannot exceed the session duration.")
        if qr_expiry and late_limit and qr_expiry < late_limit:
            self.add_error("qr_expiry_minutes", "QR expiry must be at least the late arrival limit.")
        return cleaned_data
