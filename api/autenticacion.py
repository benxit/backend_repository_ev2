"""
Autenticación JWT (SimpleJWT) con las recomendaciones de seguridad aplicadas (criterio 3.1.2):

  * Access token de vida corta (30 min) + refresh token (1 día), configurables por .env.
  * Rotación del refresh token con lista negra: un refresh usado no se puede reutilizar.
  * `/api/token/revoke/` invalida el refresh (equivale a "cerrar sesión" en la API).
  * Solo obtienen token los usuarios activos con un perfil asignado (igual que el login web).
  * El token lleva el perfil (`rol`) y el usuario, pero NUNCA correo, contraseña ni otros datos personales.
  * Límite de intentos por IP en /api/token/ contra fuerza bruta (api/throttles.py).
  * Mensaje de error único ante usuario o clave incorrectos (no revela cuál de los dos falló).
"""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenObtainSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.views import (TokenBlacklistView, TokenObtainPairView, TokenRefreshView,
                                            TokenVerifyView)
from django.contrib.auth.models import update_last_login

from api.serializers import ErrorSerializer
from api.throttles import TokenRateThrottle
from usuarios.roles import rol_de


class TokenSGRSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.get_username()
        token['rol'] = rol_de(user)
        return token

    def validate(self, attrs):
        # Primero se autentica (usuario/clave/activo) y, antes de emitir tokens, se exige un perfil
        data = TokenObtainSerializer.validate(self, attrs)
        if rol_de(self.user) is None:
            raise AuthenticationFailed('El usuario no tiene un perfil asignado.', 'sin_perfil')
        refresh = self.get_token(self.user)
        data['refresh'] = str(refresh)
        data['access'] = str(refresh.access_token)
        data['rol'] = rol_de(self.user)
        if api_settings.UPDATE_LAST_LOGIN:
            update_last_login(None, self.user)
        return data


class TokenRespuestaSerializer(serializers.Serializer):
    access = serializers.CharField(help_text='Token de acceso: se envía en el encabezado Authorization: Bearer <access>.')
    refresh = serializers.CharField(help_text='Token de renovación: sirve para pedir un nuevo access.')
    rol = serializers.CharField(help_text='Perfil del usuario.')


class RenovarRespuestaSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField(help_text='Nuevo refresh (el anterior queda invalidado).')


_ERRORES = {400: ErrorSerializer, 401: ErrorSerializer, 429: ErrorSerializer}


@extend_schema(
    tags=['Autenticación'], summary='Obtener tokens (login)', auth=[], responses={200: TokenRespuestaSerializer, **_ERRORES},
    description='Entrega un par `access` + `refresh` si usuario y contraseña son correctos. '
                'Los intentos por minuto están limitados por IP.',
    examples=[OpenApiExample('Credenciales', request_only=True, value={'username': 'tu_usuario', 'password': 'tu_contraseña'}),
              OpenApiExample('Credenciales incorrectas', response_only=True, status_codes=['401'],
                             value={'codigo': 401, 'error': 'Unauthorized',
                                    'mensaje': 'No se encontró una cuenta activa con las credenciales dadas'})])
class TokenView(TokenObtainPairView):
    serializer_class = TokenSGRSerializer
    throttle_classes = [TokenRateThrottle]


@extend_schema(
    tags=['Autenticación'], summary='Renovar el access token', auth=[],
    description='Cambia un `refresh` vigente por un nuevo `access` (y un nuevo `refresh`: el anterior deja de servir).',
    responses={200: RenovarRespuestaSerializer, **_ERRORES})
class RenovarView(TokenRefreshView):
    """Usa el límite general (anon): renovar no debe gastar los intentos de login."""


@extend_schema(
    tags=['Autenticación'], summary='Verificar un token', auth=[],
    description='Responde 200 con `{}` si el token es válido y 401 si está vencido o fue revocado.',
    responses={200: OpenApiTypes.OBJECT, **_ERRORES})
class VerificarView(TokenVerifyView):
    pass


@extend_schema(
    tags=['Autenticación'], summary='Revocar el refresh token (cerrar sesión)', auth=[],
    description='Agrega el `refresh` a la lista negra: ya no se podrá usar para renovar. '
                'El access vigente deja de servir al vencer (máx. 30 minutos).',
    responses={200: OpenApiTypes.OBJECT, **_ERRORES})
class RevocarView(TokenBlacklistView):
    pass
