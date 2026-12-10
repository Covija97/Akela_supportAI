from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

def home(request):
    perfil = getattr(request.user, 'perfil', None)
    datos = (perfil.grupo, perfil.rama) if perfil else ()
    return render(request, 'index.html', {
        'page_name': 'Inicio',
        'subtitulo': ' · '.join(str(dato) for dato in datos if dato),
    })

@require_http_methods(['GET', 'POST'])
def login_view(request):
    destino = request.POST.get('next', request.GET.get('next', ''))
    if not url_has_allowed_host_and_scheme(destino, {request.get_host()}, require_https=request.is_secure()):
        destino = ''
    context = {'page_name': 'Iniciar sesión', 'destino': destino}
    if request.method == 'POST':
        usuario = request.POST.get('username', '')
        user = authenticate(
            request,
            username=usuario,
            password=request.POST.get('password'),
        )
        if user is not None:
            login(request, user)
            return redirect(destino or 'home')
        context.update(username=usuario, error='Usuario o contraseña incorrectos')
    return render(request, 'login.html', context)

@require_POST
def logout_view(request):
    logout(request)
    return redirect('login')
