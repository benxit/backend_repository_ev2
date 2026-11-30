from django.conf import settings
from django.conf.urls.static import static
from django.http import JsonResponse
from django.urls import include, path
from django.views import defaults

from usuarios import views as user_views

# IMPORTANTE: no se publica la URL de Django Admin (admin/).
# Toda la administración del sistema se hace con nuestras propias páginas (Django Templates).

urlpatterns = [
    path('', user_views.login_view, name='login'),
    path('', include('usuarios.urls')),
    path('organizacion/', include('organizacionApp.urls')),
    path('atenciones/', include('atencionApp.urls')),
    # Evaluación Sumativa 4: API RESTful (JWT + Swagger en /api/swagger/)
    path('api/', include('api.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)


# Errores 404 y 500 fuera de las vistas de DRF (ruta inexistente, fallo no capturado):
# bajo /api/ responden JSON; en el resto del sitio se conservan las páginas HTML de siempre.
def handler404(request, exception):
    if request.path.startswith('/api/'):
        return JsonResponse({'codigo': 404, 'error': 'Not Found',
                             'mensaje': 'La ruta solicitada no existe en la API.'}, status=404)
    return defaults.page_not_found(request, exception)


def handler500(request):
    if request.path.startswith('/api/'):
        return JsonResponse({'codigo': 500, 'error': 'Internal Server Error',
                             'mensaje': 'Ocurrió un error interno en el servidor. Intenta nuevamente más tarde.'},
                            status=500)
    return defaults.server_error(request)
