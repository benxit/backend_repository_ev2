from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from usuarios import views as user_views

# IMPORTANTE: no se publica la URL de Django Admin (admin/).
# Toda la administración del sistema se hace con nuestras propias páginas (Django Templates).

urlpatterns = [
    path('', user_views.login_view, name='login'),
    path('', include('usuarios.urls')),
    path('organizacion/', include('organizacionApp.urls')),
    path('atenciones/', include('atencionApp.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
