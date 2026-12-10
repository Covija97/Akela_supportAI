from django.urls import path
from apps.usuario import views

app_name = 'usuario'

urlpatterns = [
    path('perfil/', views.perfil, name='perfil'),
    path('perfil/editar/', views.perfil_editar, name='perfil_editar'),
    path('usuarios/', views.UsuariosView.as_view(), name='usuarios'),
    path('roles/', views.roles, name='roles'),
    path('roles/<str:rol>/', views.roles, name='roles_editar'),
    path('usuarios/nuevo/', views.usuario_editar, name='usuario_nuevo'),
    path('usuarios/<int:pk>/editar/', views.usuario_editar, name='usuario_editar'),
    path('usuarios/<int:pk>/clave/', views.usuario_clave, name='usuario_clave'),
    path('usuarios/<int:pk>/eliminar/', views.usuario_eliminar, name='usuario_eliminar'),
]
