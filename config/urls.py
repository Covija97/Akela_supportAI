"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import path, include

from config import views

app_name="config"
urlpatterns = [
    # Admin view
    path("admin/", admin.site.urls, name="admin"),

    # Home view
    path("", views.home, name="home"),

    # Login views
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Apps views
    path('usuario/',include('apps.usuario.urls')),
    path('planificacion/',include('apps.planificacion.urls')),
    path('grupo/',include('apps.grupo.urls')),
    path('campamentos/', include('apps.campamentos.urls')),
]
