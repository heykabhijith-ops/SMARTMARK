from django import forms

from accounts.models import User

from .models import LeaveApplication


class LeaveApplicationForm(forms.ModelForm):
    class Meta:
        model = LeaveApplication
        fields = ("teacher", "title", "reason", "start_date", "end_date", "attachment")
        widgets = {
            "teacher": forms.Select(),
            "title": forms.TextInput(attrs={"placeholder": "Reason title"}),
            "reason": forms.Textarea(attrs={"rows": 4, "placeholder": "Explain why you need leave"}),
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        teachers = User.objects.filter(role=User.TEACHER, is_superuser=False).order_by("full_name").distinct()
        if user is not None:
            self.fields["teacher"].queryset = teachers
        else:
            self.fields["teacher"].queryset = teachers
        self.fields["teacher"].empty_label = "Select a teacher"
        self.fields["teacher"].help_text = "Choose the teacher who should review this leave request."

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "End date cannot be earlier than start date.")
        return cleaned_data
