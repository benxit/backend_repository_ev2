"""
Manejo seguro y uniforme de errores de la API (criterio: "Manejo seguro de errores").

Todo error sale en JSON con el mismo formato:

    {"codigo": 400, "error": "Bad Request", "mensaje": "Los datos enviados no son válidos.", "detalle": {...}}

- Nunca se filtran trazas, nombres de tablas ni mensajes internos: los errores inesperados se
  registran en el log del servidor y el cliente solo recibe un mensaje genérico (500).
- Borrar un registro del que dependen otros (FK RESTRICT) responde 409 con un mensaje claro.
"""
import logging
from http import HTTPStatus

from django.db import IntegrityError
from django.db.models import ProtectedError, RestrictedError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger('api')


class Conflicto(APIException):
    """409: la petición es válida pero choca con el estado actual de los datos."""
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'La operación no se puede realizar por el estado actual del registro.'
    default_code = 'conflicto'


def _cuerpo(codigo, mensaje, detalle=None):
    cuerpo = {'codigo': codigo, 'error': HTTPStatus(codigo).phrase, 'mensaje': mensaje}
    if detalle:
        cuerpo['detalle'] = detalle
    return cuerpo


def manejador_excepciones(exc, context):
    if isinstance(exc, (ProtectedError, RestrictedError)):
        exc = Conflicto('No se puede eliminar el registro porque otros registros dependen de él '
                        '(por ejemplo funcionarios o atenciones asociados).')
    elif isinstance(exc, Http404):
        exc = NotFound('No se encontró el registro solicitado.')   # sin nombres internos de modelos
    elif isinstance(exc, IntegrityError):
        exc = Conflicto('El registro entra en conflicto con otro existente (dato duplicado o relación inválida).')

    response = exception_handler(exc, context)
    if response is None:
        # Error no previsto: queda en el log del servidor; al cliente no se le revela nada interno
        logger.exception('Error no controlado en %s', getattr(context.get('request'), 'path', '?'))
        return Response(_cuerpo(500, 'Ocurrió un error interno en el servidor. Intenta nuevamente más tarde.'),
                        status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    datos = response.data
    if isinstance(exc, ValidationError):
        response.data = _cuerpo(response.status_code, 'Los datos enviados no son válidos.', datos)
    else:
        mensaje = datos.get('detail') if isinstance(datos, dict) else None
        response.data = _cuerpo(response.status_code, str(mensaje or exc))
    return response
