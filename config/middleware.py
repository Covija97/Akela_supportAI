from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect
from django.urls import reverse

class LoginRequiredMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if not request.user.is_authenticated and request.path != reverse('login'):
            if request.method in ('GET', 'HEAD'):
                return redirect_to_login(request.get_full_path(), login_url=reverse('login'))
            return redirect('login')
        return self.get_response(request)
