from django.urls import path

from . import views


app_name = 'campamentos'

urlpatterns = [
    path('rutas/', views.rutas, name='rutas'),
    path('rutas/nueva/', views.ruta_formulario, name='ruta_nueva'),
    path('rutas/<int:pk>/', views.ruta_detalle, name='ruta_detalle'),
    path('rutas/<int:pk>/editar/', views.ruta_formulario, name='ruta_editar'),
    path('rutas/<int:pk>/eliminar/', views.ruta_eliminar, name='ruta_eliminar'),
    path('lugares/', views.lugares, name='lugares'),
    path('lugares/nuevo/', views.lugar_formulario, name='lugar_nuevo'),
    path('lugares/<int:pk>/', views.lugar_detalle, name='lugar_detalle'),
    path('lugares/<int:pk>/fotos/<int:foto_pk>/', views.lugar_foto, name='lugar_foto'),
    path('lugares/<int:pk>/editar/', views.lugar_formulario, name='lugar_editar'),
    path('lugares/<int:pk>/eliminar/', views.lugar_eliminar, name='lugar_eliminar'),
]
