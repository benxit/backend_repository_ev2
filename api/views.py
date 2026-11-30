"""
Vistas de la API RESTful (criterio 3.1.4).

Un ViewSet por recurso; cada uno entrega GET (lista y detalle), POST, PUT, PATCH y DELETE.
Las reglas de acceso son las mismas de la aplicación web: permisos view/add/change/delete de Django por perfil.
"""
from django.contrib.auth.models import Permission
from django.db import transaction
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from api.documentacion import documentar
from api.excepciones import Conflicto
from api.permisos import PermisosDeModelo, PuedeCambiarEstado, TienePerfil, es_administrador
from api.serializers import (AtencionPublicaSerializer, AtencionSerializer, CambioEstadoSerializer,
                             CargoSerializer, DelegacionSerializer, ErrorSerializer, FiltroAtencionSerializer,
                             FuncionarioPublicoSerializer, FuncionarioSerializer,
                             PerfilSerializer, SeguimientoSerializer, ServicioSerializer)
from atencionApp.models import Atencion, Seguimiento
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from usuarios.roles import rol_de


class BaseViewSet(viewsets.ModelViewSet):
    """Base común: autenticación JWT + perfil asignado + permisos de modelo + serializer según el perfil."""
    permission_classes = [IsAuthenticated, TienePerfil, PermisosDeModelo]
    serializer_publico = None          # serializer reducido para quien no es Administrador (solo lectura)
    nombre_registro = 'registro'
    search_fields = []
    # Solo se puede ordenar por campos públicos (ordenar por RUN o correo filtraría información sensible)
    ordering_fields = ['id']

    def get_serializer_class(self):
        if self.serializer_publico and self.action in ('list', 'retrieve') and not es_administrador(self.request.user):
            return self.serializer_publico
        return self.serializer_class

    def destroy(self, request, *args, **kwargs):
        objeto = self.get_object()
        etiqueta = str(objeto)
        objeto.delete()   # si tiene dependientes (FK RESTRICT) el manejador de errores responde 409
        return Response({'mensaje': f'Registro eliminado correctamente: {self.nombre_registro} «{etiqueta}».'},
                        status=status.HTTP_200_OK)


@documentar('Delegaciones', 'delegación', 'delegaciones', DelegacionSerializer,
            ejemplo={'nombre': 'Las Compañías Norte', 'sector': 'URBANO', 'direccion': 'Av. Cuatro Esquinas 1500',
                     'telefono': '+56 51 220 0000', 'activa': True})
class DelegacionViewSet(BaseViewSet):
    queryset = Delegacion.objects.all()
    serializer_class = DelegacionSerializer
    nombre_registro = 'delegación'
    search_fields = ['nombre', 'direccion']
    ordering_fields = ['id', 'nombre']


@documentar('Cargos', 'cargo', 'cargos', CargoSerializer,
            ejemplo={'nombre': 'Coordinador Territorial', 'descripcion': 'Coordina con organizaciones del sector.'})
class CargoViewSet(BaseViewSet):
    queryset = Cargo.objects.all()
    serializer_class = CargoSerializer
    nombre_registro = 'cargo'
    search_fields = ['nombre', 'descripcion']
    ordering_fields = ['id', 'nombre']


@documentar('Servicios', 'servicio', 'servicios', ServicioSerializer,
            ejemplo={'codigo': 'SOC-09', 'nombre': 'Orientación en beneficios sociales', 'tipo': 'SOCIAL',
                     'plazo_dias': 5, 'descripcion': 'Orientación presencial.', 'activo': True})
class ServicioViewSet(BaseViewSet):
    queryset = Servicio.objects.all()
    serializer_class = ServicioSerializer
    nombre_registro = 'servicio'
    search_fields = ['codigo', 'nombre']
    ordering_fields = ['id', 'codigo', 'nombre', 'plazo_dias']


@documentar('Funcionarios', 'funcionario', 'funcionarios', FuncionarioSerializer,
            serializer_publico=FuncionarioPublicoSerializer,
            ejemplo={'run': '12.345.678-5', 'nombre': 'Camila', 'paterno': 'Soto', 'materno': 'Reyes', 'sexo': 'F',
                     'email': 'camila.soto@laserena.cl', 'telefono': '+56 9 1234 5678',
                     'fecha_ingreso': '2026-03-01', 'cargo': 2, 'delegacion': 1, 'activo': True})
class FuncionarioViewSet(BaseViewSet):
    queryset = Funcionario.objects.select_related('cargo', 'delegacion')
    serializer_class = FuncionarioSerializer
    serializer_publico = FuncionarioPublicoSerializer
    nombre_registro = 'funcionario'
    # Solo se busca por campos públicos: si no, un perfil restringido podría deducir RUN o correo por tanteo
    search_fields = ['nombre', 'paterno', 'materno']
    ordering_fields = ['id', 'nombre', 'paterno', 'delegacion']


@documentar('Atenciones', 'atención', 'atenciones', AtencionSerializer,
            serializer_publico=AtencionPublicaSerializer, parametros=[FiltroAtencionSerializer],
            ejemplo={'fecha': '2026-11-20', 'delegacion': 1, 'servicio': 1, 'funcionario': 2, 'prioridad': 'MEDIA',
                     'vecino_run': '13.579.246-2', 'vecino_nombre': 'Rosa Elena Campos',
                     'vecino_telefono': '+56 9 8765 4321', 'vecino_email': 'rosa.campos@correo.cl',
                     'descripcion': 'Consulta por postulación a subsidio habitacional.'})
class AtencionViewSet(BaseViewSet):
    """Transacción del negocio: registro de atención ciudadana + seguimiento de estados."""
    serializer_class = AtencionSerializer
    serializer_publico = AtencionPublicaSerializer
    nombre_registro = 'atención'
    search_fields = ['folio', 'vecino_nombre']
    ordering_fields = ['id', 'folio', 'fecha', 'prioridad', 'estado', 'fecha_compromiso']

    def get_queryset(self):
        qs = Atencion.objects.select_related('delegacion', 'servicio', 'funcionario', 'registrado_por')
        if getattr(self, 'swagger_fake_view', False):
            return qs.none()
        user = self.request.user
        # Igual que en la web: el Administrativo solo ve las atenciones que él registró
        if not user.has_perm('atencionApp.ver_todas_atencion'):
            qs = qs.filter(registrado_por=user)
        if self.action == 'list':
            filtro = FiltroAtencionSerializer(data=self.request.query_params)
            filtro.is_valid(raise_exception=True)
            d = filtro.validated_data
            if 'q' in d:
                condicion = Q(folio__icontains=d['q']) | Q(vecino_nombre__icontains=d['q'])
                if es_administrador(user):   # buscar por RUN solo el Administrador (dato sensible)
                    condicion |= Q(vecino_run__icontains=d['q'])
                qs = qs.filter(condicion)
            if 'estado' in d:
                qs = qs.filter(estado=d['estado'])
            if 'delegacion' in d:
                qs = qs.filter(delegacion_id=d['delegacion'])
            if 'servicio' in d:
                qs = qs.filter(servicio_id=d['servicio'])
            if 'desde' in d:
                qs = qs.filter(fecha__gte=d['desde'])
            if 'hasta' in d:
                qs = qs.filter(fecha__lte=d['hasta'])
        return qs

    def get_serializer_class(self):
        if self.action == 'cambiar_estado':
            return CambioEstadoSerializer
        if self.action == 'seguimientos':
            return SeguimientoSerializer
        return super().get_serializer_class()

    def perform_create(self, serializer):
        # Todo o nada: si falla el historial, tampoco se guarda la atención (igual que en la web)
        with transaction.atomic():
            atencion = serializer.save(registrado_por=self.request.user)
            Seguimiento.objects.create(atencion=atencion, estado_nuevo='INGRESADA', usuario=self.request.user,
                                       observacion='Atención registrada.')

    def perform_update(self, serializer):
        if serializer.instance.estado != 'INGRESADA':
            raise Conflicto('Solo se pueden modificar atenciones en estado «Ingresada».')
        serializer.save()

    @extend_schema(tags=['Atenciones'], summary='Cambiar el estado de una atención',
                   description='Aplica una transición permitida (Ingresada → En proceso → Resuelta/Anulada) y deja '
                               'el cambio en el historial. Requiere el permiso *cambiar_estado_atencion* '
                               '(Administrador y Supervisor).',
                   request=CambioEstadoSerializer,
                   responses={200: AtencionSerializer, 400: ErrorSerializer, 401: ErrorSerializer,
                              403: ErrorSerializer, 404: ErrorSerializer, 409: ErrorSerializer})
    @action(detail=True, methods=['post'], url_path='cambiar-estado', permission_classes=[IsAuthenticated, TienePerfil, PuedeCambiarEstado])
    def cambiar_estado(self, request, pk=None):
        entrada = CambioEstadoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        with transaction.atomic():
            # Se bloquea la fila: si dos supervisores cambian a la vez, el segundo ve el estado nuevo
            actual = Atencion.objects.select_for_update().get(pk=self.get_object().pk)
            nuevo = entrada.validated_data['estado_nuevo']
            if nuevo not in dict(actual.estados_siguientes):
                permitidos = ', '.join(e for e, _ in actual.estados_siguientes) or 'ninguno (atención cerrada)'
                raise Conflicto(f'No se puede pasar de {actual.estado} a {nuevo}. Estados permitidos: {permitidos}.')
            Seguimiento.objects.create(atencion=actual, estado_anterior=actual.estado, estado_nuevo=nuevo,
                                       observacion=entrada.validated_data['observacion'], usuario=request.user)
            actual.estado = nuevo
            actual.save(update_fields=['estado', 'actualizado'])
        clase = AtencionSerializer if es_administrador(request.user) else AtencionPublicaSerializer
        return Response(clase(actual, context=self.get_serializer_context()).data)

    @extend_schema(tags=['Atenciones'], summary='Historial de seguimiento de una atención',
                   responses={200: SeguimientoSerializer(many=True), 401: ErrorSerializer,
                              403: ErrorSerializer, 404: ErrorSerializer})
    @action(detail=True, methods=['get'], pagination_class=None)
    def seguimientos(self, request, pk=None):
        atencion = self.get_object()
        datos = SeguimientoSerializer(atencion.seguimientos.select_related('usuario'), many=True)
        return Response(datos.data)


# ----------------------------------------------------------------------------- Utilidades
@extend_schema(tags=['Autenticación'], summary='Perfil del usuario autenticado',
               description='Devuelve quién eres según el token: usuario, perfil y permisos. '
                           'Sirve para comprobar que el access token funciona.',
               responses={200: PerfilSerializer, 401: ErrorSerializer, 403: ErrorSerializer})
@api_view(['GET'])
@permission_classes([IsAuthenticated, TienePerfil])
def perfil(request):
    user = request.user
    permisos = sorted(p.split('.')[1] for p in user.get_all_permissions()) if not user.is_superuser else \
        sorted(Permission.objects.values_list('codename', flat=True))
    return Response({'username': user.get_username(), 'nombre': user.get_full_name() or user.get_username(),
                     'rol': rol_de(user), 'permisos': permisos})


@extend_schema(exclude=True)
@api_view(['GET'])
@permission_classes([AllowAny])
@throttle_classes([AnonRateThrottle])
def raiz(request):
    """Punto de entrada público: indica dónde está la documentación y cómo autenticarse."""
    base = request.build_absolute_uri('/api/')
    return Response({
        'nombre': 'SGR La Serena - API RESTful', 'version': '1.0.0',
        'documentacion': base + 'swagger/', 'redoc': base + 'redoc/', 'esquema_openapi': base + 'schema/',
        'autenticacion': {'obtener_token': base + 'token/', 'renovar_token': base + 'token/refresh/',
                          'verificar_token': base + 'token/verify/', 'revocar_token': base + 'token/revoke/'},
        'recursos': {n: base + n + '/' for n in ['delegaciones', 'cargos', 'servicios', 'funcionarios', 'atenciones']},
    })
