from django import forms


class AttendanceScanForm(forms.Form):
    qr_payload = forms.CharField(
        required=False,
        widget=forms.Textarea(
            attrs={
                "rows": 5,
                "placeholder": "Camera scan or file upload will fill this automatically.",
            }
        )
    )
    qr_image = forms.ImageField(
        required=False,
        widget=forms.ClearableFileInput(attrs={"hidden": True, "accept": "image/*"}),
    )
