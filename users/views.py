from django.shortcuts import render
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login
from django.urls import reverse_lazy
from django.views.generic import FormView 
from django.contrib.auth.views import LoginView as DjangoLoginView
from .forms import LoginForm

# Create your views here.
class SignUpView(FormView):
    form_class = UserCreationForm
    success_url = reverse_lazy("home")
    template_name = "registration/signup.html"

    def form_valid(self, form):
        user = form.save()
        username = form.cleaned_data["username"]
        raw_password = form.cleaned_data["password1"]

        user = authenticate(self.request, username=username, password=raw_password)
        login(self.request, user)

        return super().form_valid(form)
    

class LoginView(DjangoLoginView):
    form_class = LoginForm
    template_name = "registration/login.html"
    success_url = reverse_lazy("home")
    redirect_authenticated_user = True


