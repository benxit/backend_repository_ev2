"""
Rutas de la API (todas cuelgan de /api/, ver config/urls.py).

    /api/                         índice público de la API
    /api/token/                   POST  obtener access + refresh
    /api/token/refresh/           POST  renovar
    /api/token/verify/            POST  verificar
    /api/token/revoke/            POST  revocar el refresh (logout)
    /api/perfil/                  GET   quién soy según el token
    /api/delegaciones/ ... /api/atenciones/   recursos REST (GET, POST, PUT, PATCH, DELETE)
    /api/swagger/ /api/redoc/ /api/schema/    documentación OpenAPI
"""
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import SimpleRouter

from api import autenticacion, views

router = SimpleRouter()
router.register('delegaciones', views.DelegacionViewSet, basename='api-delegacion')
router.register('cargos', views.CargoViewSet, basename='api-cargo')
router.register('servicios', views.ServicioViewSet, basename='api-servicio')
router.register('funcionarios', views.FuncionarioViewSet, basename='api-funcionario')
router.register('atenciones', views.AtencionViewSet, basename='api-atencion')

urlpatterns = [
    path('', views.raiz, name='api-raiz'),
    path('token/', autenticacion.TokenView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', autenticacion.RenovarView.as_view(), name='token_refresh'),
    path('token/verify/', autenticacion.VerificarView.as_view(), name='token_verify'),
    path('token/revoke/', autenticacion.RevocarView.as_view(), name='token_revoke'),
    path('perfil/', views.perfil, name='api-perfil'),
    path('schema/', SpectacularAPIView.as_view(), name='schema'),
    path('swagger/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
    path('', include(router.urls)),
]
