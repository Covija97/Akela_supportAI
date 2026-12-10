from django.urls import path
from apps.grupo import views

app_name = 'grupo'

urlpatterns = [
    # Main view
    path('', views.grupo, name='grupo'),
    path('grupos/', views.GruposView.as_view(), name='grupos'),
    path('encabezados/', views.EncabezadosView.as_view(), name='encabezados'),
    path('encabezados/nuevo/', views.encabezado_formulario, name='encabezado_nuevo'),
    path('encabezados/<int:pk>/editar/', views.encabezado_formulario, name='encabezado_editar'),
    path('encabezados/logos/<int:pk>/', views.encabezado_logo, name='encabezado_logo'),
    path('nuevo/', views.grupo_formulario, name='grupo_nuevo'),
    path('<int:pk>/editar/', views.grupo_formulario, name='grupo_editar'),
]
