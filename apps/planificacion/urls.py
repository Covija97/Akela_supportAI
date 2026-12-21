from django.urls import path
from apps.planificacion import views

app_name = 'planificacion'

urlpatterns = [
    # Main view
    path('', views.planificacion, name='planificacion'),

    path('diseno-pdf/', views.diseno_pdf, name='diseno_pdf'),

    # programaciones views
    path('calendario/', views.CalendarioProgramaciones.as_view(), name='calendario'),
    path('programaciones/<int:pk>/aprobar/', views.AprobarProgramacion.as_view(), name='programacion_aprobar'),
    path('programaciones/', views.programaciones.as_view(), name='programaciones'),
    path('programaciones/nueva/', views.programacion_nueva.as_view(), name='programacion_nueva'),
    path('programaciones/<int:pk>/', views.ProgramacionDetalle.as_view(http_method_names=['get', 'head']),
         name='programacion_detalle'),
    path('programaciones/<int:pk>/pdf/', views.ProgramacionPDF.as_view(), name='programacion_pdf'),
    path('programaciones/<int:pk>/pdf/vista-previa/',
         views.ProgramacionPDF.as_view(descargar=False), name='programacion_pdf_vista_previa'),
    path('programaciones/<int:pk>/actividades/<int:actividad_pk>/comentarios/',
         views.ProgramacionDetalle.as_view(http_method_names=['get', 'post']), name='actividad_comentar'),
    path('programaciones/<int:pk>/actividades/<int:actividad_pk>/comentarios/<int:comentario_pk>/corregir/',
         views.ProgramacionDetalle.as_view(http_method_names=['post']), name='comentario_corregir'),
    path('programaciones/editar/<pk>', views.programacion_editar.as_view(), name='programacion_editar'),
    path('programaciones/<int:pk>/eliminar/', views.programacion_eliminar.as_view(), name='programacion_eliminar'),

    # actividades views
    path('actividades/', views.actividades.as_view(), name='actividades'),
    path('actividades/buscar/', views.buscar_actividades, name='buscar_actividades'),
    path('actividades/nueva/', views.actividad_nueva.as_view(), name='actividad_nueva'),
    path('actividades/editar/<pk>', views.actividad_editar.as_view(), name='actividad_editar'),

    # objetivos views
    path('objetivos/', views.objetivos.as_view(), name='objetivos'),
    path('objetivos/nuevo/', views.objetivo_nuevo.as_view(), name='objetivo_nuevo'),
    path('objetivos/editar/<pk>', views.objetivo_editar.as_view(), name='objetivo_editar'),
]
