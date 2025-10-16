from django import forms
from django.contrib.auth.forms import AuthenticationForm

class LoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({
            "class": "input",
            "id": "email",
            "placeholder": "you@example.com",
            "autocomplete": "email"
        })
        self.fields["password"].widget.attrs.update({
            "class": "input",
            "id": "password",
            "placeholder": "••••••••",
            "autocomplete": "current-password"
        })