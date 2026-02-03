from types import SimpleNamespace
from django.core.paginator import InvalidPage
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

class CustomPagination(PageNumberPagination):
    """
    Clase de paginación personalizada para uso en todas las aplicaciones.
    Proporciona una estructura consistente para las respuestas paginadas.
    """
    page_size = 10  # Tamaño de página por defecto
    page_size_query_param = 'page_size'  # Permitir al cliente especificar el tamaño
    max_page_size = 100  # Límite máximo de elementos por página

    def paginate_queryset(self, queryset, request, view=None):
        """
        Evita 500 en páginas fuera de rango y devuelve la última página válida.
        """
        self.request = request
        page_size = self.get_page_size(request)
        if not page_size:
            return None

        paginator = self.django_paginator_class(queryset, page_size)
        page_number = self.get_page_number(request, paginator)

        try:
            self.page = paginator.page(page_number)
        except InvalidPage:
            if paginator.count == 0:
                self.page = SimpleNamespace(paginator=paginator, number=1)
                return []
            self.page = paginator.page(paginator.num_pages)

        self.display_page_controls = self.template is not None
        return list(self.page)
    
    def get_paginated_response(self, data):
        """
        Formato personalizado para respuestas paginadas
        """
        return Response({
            'links': {
                'next': self.get_next_link(),
                'previous': self.get_previous_link()
            },
            'count': self.page.paginator.count,
            'total_pages': self.page.paginator.num_pages,
            'current_page': self.page.number,
            'results': data
        })

class LargeResultsSetPagination(CustomPagination):
    """
    Paginación para conjuntos de resultados grandes
    """
    page_size = 50
    max_page_size = 200

class SmallResultsSetPagination(CustomPagination):
    """
    Paginación para conjuntos de resultados pequeños
    """
    page_size = 5
    max_page_size = 20
