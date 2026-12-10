from django.db.models import Q
from django.views.generic import ListView


class ListadoView(ListView):
    paginate_by = 20
    campos_busqueda = ('nombre',)
    titulo = ''
    url_create = ''
    url_update = ''
    texto_crear = ''
    texto_busqueda = 'Buscar por nombre'

    def get_queryset(self):
        queryset = super().get_queryset()
        self.consulta = self.request.GET.get('q', '').strip()
        if self.consulta:
            coincidencias = Q()
            for campo in self.campos_busqueda:
                coincidencias |= Q(**{f'{campo}__icontains': self.consulta})
            queryset = queryset.filter(coincidencias)
        return queryset

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            page_name=self.titulo,
            consulta=self.consulta,
            url_create=self.url_create,
            url_update=self.url_update,
            texto_crear=self.texto_crear,
            texto_busqueda=self.texto_busqueda,
            **kwargs,
        )

    def paginate_queryset(self, queryset, page_size):
        paginator = self.get_paginator(queryset, page_size)
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))
        return paginator, page, page.object_list, page.has_other_pages()
