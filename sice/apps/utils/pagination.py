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