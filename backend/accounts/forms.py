from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class ApplicationUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email",)


class ApplicationUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"
