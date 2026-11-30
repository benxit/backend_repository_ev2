"""
Documentación Swagger/OpenAPI de los ViewSets (criterio de la evaluación: endpoints documentados,
parámetros de entrada, respuestas posibles y ejemplos JSON).

`@documentar(...)` aplica `@extend_schema_view` a las 6 operaciones estándar de un ViewSet
(listar, detalle, crear, reemplazar, modificar parcialmente, eliminar) para no repetir lo mismo 5 veces.
"""
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view

from api.serializers import ErrorSerializer, MensajeSerializer

EJEMPLO_400 = OpenApiExample(
    'Error de validación', response_only=True, status_codes=['400'],
    value={'codigo': 400, 'error': 'Bad Request', 'mensaje': 'Los datos enviados no son válidos.',
           'detalle': {'nombre': ['Este campo es obligatorio.']}})
EJEMPLO_401 = OpenApiExample(
    'Sin token o token vencido', response_only=True, status_codes=['401'],
    value={'codigo': 401, 'error': 'Unauthorized',
           'mensaje': 'Las credenciales de autenticación no se proveyeron.'})
EJEMPLO_403 = OpenApiExample(
    'Perfil sin permiso', response_only=True, status_codes=['403'],
    value={'codigo': 403, 'error': 'Forbidden', 'mensaje': 'No tiene permiso para realizar esta acción.'})
EJEMPLO_404 = OpenApiExample(
    'No existe', response_only=True, status_codes=['404'],
    value={'codigo': 404, 'error': 'Not Found', 'mensaje': 'No encontrado.'})


def documentar(tag, singular, plural, serializer, ejemplo=None, serializer_publico=None, parametros=None):
    nota = ''
    if serializer_publico:
        nota = (' **Protección de datos:** el Administrador recibe todos los campos; Supervisor y Administrativo '
                'reciben solo los campos públicos (sin datos sensibles).')
    ejemplos = ([OpenApiExample(f'Ejemplo de {singular}', value=ejemplo, request_only=True)] if ejemplo else [])
    errores = {401: ErrorSerializer, 403: ErrorSerializer}
    ejemplos_error = [EJEMPLO_401, EJEMPLO_403]

    def decorador(clase):
        return extend_schema_view(
            list=extend_schema(
                tags=[tag], summary=f'Listar {plural}', parameters=parametros or [],
                description=f'Lista paginada de {plural}. Admite `search`, `ordering` y `page`.' + nota,
                responses={200: serializer, **errores}, examples=ejemplos_error),
            retrieve=extend_schema(
                tags=[tag], summary=f'Ver detalle: {singular}',
                description=nota.strip() or None,
                responses={200: serializer, **errores, 404: ErrorSerializer}, examples=ejemplos_error + [EJEMPLO_404]),
            create=extend_schema(
                tags=[tag], summary=f'Registrar: {singular}', request=serializer, examples=ejemplos + [EJEMPLO_400] + ejemplos_error,
                description=f'Crea un registro ({singular}). Responde 201 con el registro creado.' + nota,
                responses={201: serializer, 400: ErrorSerializer, **errores}),
            update=extend_schema(
                tags=[tag], summary=f'Reemplazar: {singular} (PUT, todos los campos)', request=serializer,
                examples=ejemplos + [EJEMPLO_400, EJEMPLO_404], responses={200: serializer, 400: ErrorSerializer, **errores, 404: ErrorSerializer}),
            partial_update=extend_schema(
                tags=[tag], summary=f'Modificar: {singular} (PATCH, solo algunos campos)', request=serializer,
                examples=[EJEMPLO_400, EJEMPLO_404], responses={200: serializer, 400: ErrorSerializer, **errores, 404: ErrorSerializer}),
            destroy=extend_schema(
                tags=[tag], summary=f'Eliminar: {singular}',
                description='Elimina el registro. Si otros registros dependen de él responde **409 Conflict**.',
                examples=[OpenApiExample('Eliminado', response_only=True, status_codes=['200'],
                                         value={'mensaje': f'Registro eliminado correctamente: {singular} «Ejemplo».'}),
                          EJEMPLO_404],
                responses={200: MensajeSerializer, **errores, 404: ErrorSerializer, 409: ErrorSerializer}),
        )(clase)
    return decorador
