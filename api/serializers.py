"""
Serializers de la API (criterio 3.1.1 / 3.1.3: serializers y respuestas JSON).

Protección de datos sensibles (requisito 5 de la evaluación) con dos niveles por entidad:
  * XxxSerializer          -> todos los campos. Lo usa el perfil Administrador.
  * XxxPublicoSerializer   -> solo campos públicos / operacionales. Lo usan Supervisor y Administrativo
                              al consultar (GET).
Además, cuando un perfil no-Administrador ESCRIBE (POST/PUT/PATCH), la respuesta pasa por
`SerializadorProtegido.to_representation`, que vuelve a quitar los campos sensibles: así nunca se
devuelve un dato sensible a quien no corresponde, por ninguna ruta.

Las validaciones reutilizan las mismas reglas de los formularios de la aplicación web
(RUN con dígito verificador, teléfonos, fechas, reglas de negocio de la atención).
"""
import re
from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from api.permisos import es_administrador
from atencionApp.choices import estados
from atencionApp.models import Atencion, Seguimiento
from organizacionApp.forms import validar_telefono
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from organizacionApp.validadores import formatear_run, validar_run


class SerializadorProtegido(serializers.ModelSerializer):
    """Serializer completo que oculta `campos_sensibles` a quien no sea Administrador."""
    campos_sensibles = ()

    def to_representation(self, instance):
        datos = super().to_representation(instance)
        request = self.context.get('request')
        if request is None or not es_administrador(request.user):
            for campo in self.campos_sensibles:
                datos.pop(campo, None)
        return datos


class ErrorSerializer(serializers.Serializer):
    """Formato de todos los errores (solo para documentar en Swagger)."""
    codigo = serializers.IntegerField(help_text='Código HTTP.')
    error = serializers.CharField(help_text='Nombre del código HTTP.')
    mensaje = serializers.CharField(help_text='Explicación legible del error.')
    detalle = serializers.JSONField(required=False, help_text='Errores por campo (solo en 400).')


class MensajeSerializer(serializers.Serializer):
    mensaje = serializers.CharField()


# ----------------------------------------------------------------------------- Mantenedores
class DelegacionSerializer(SerializadorProtegido):
    class Meta:
        model = Delegacion
        fields = ['id', 'nombre', 'sector', 'direccion', 'telefono', 'activa', 'creado']
        read_only_fields = ['creado']
        extra_kwargs = {
            'nombre': {'help_text': 'Nombre único de la delegación.'},
            'sector': {'help_text': 'URBANO, RURAL o COSTERO.'},
        }

    def validate_nombre(self, valor):
        valor = ' '.join(valor.split())
        if Delegacion.objects.filter(nombre__iexact=valor).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError('Ya existe una delegación con ese nombre.')
        return valor

    def validate_telefono(self, valor):
        return validar_telefono(valor)


class CargoSerializer(SerializadorProtegido):
    class Meta:
        model = Cargo
        fields = ['id', 'nombre', 'descripcion', 'creado']
        read_only_fields = ['creado']

    def validate_nombre(self, valor):
        valor = ' '.join(valor.split())
        if len(valor) < 3:
            raise serializers.ValidationError('El nombre debe tener al menos 3 caracteres.')
        if Cargo.objects.filter(nombre__iexact=valor).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError('Ya existe un cargo con ese nombre.')
        return valor


class ServicioSerializer(SerializadorProtegido):
    class Meta:
        model = Servicio
        fields = ['id', 'codigo', 'nombre', 'tipo', 'plazo_dias', 'descripcion', 'activo', 'creado']
        read_only_fields = ['creado']
        extra_kwargs = {
            'codigo': {'help_text': 'Formato AAA-99, por ejemplo SOC-01.'},
            'plazo_dias': {'help_text': 'Días de plazo de respuesta (1 a 90).'},
        }

    def validate_codigo(self, valor):
        valor = valor.strip().upper()
        if not re.match(r'^[A-Z]{2,4}-\d{2,3}$', valor):
            raise serializers.ValidationError('Formato de código: 2 a 4 letras, guion y 2 a 3 números (ej: SOC-01).')
        if Servicio.objects.filter(codigo=valor).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError('Ya existe un servicio con ese código.')
        return valor

    def validate_plazo_dias(self, valor):
        if not 1 <= valor <= 90:
            raise serializers.ValidationError('El plazo debe estar entre 1 y 90 días.')
        return valor


class FuncionarioSerializer(SerializadorProtegido):
    """Funcionario completo (Administrador). RUN, sexo, correo, teléfono e ingreso son sensibles."""
    campos_sensibles = ('run', 'sexo', 'email', 'telefono', 'fecha_ingreso', 'creado')

    run = serializers.CharField(max_length=12, help_text='RUN con dígito verificador. Ej: 12.345.678-5')
    nombre_completo = serializers.CharField(read_only=True)
    cargo_nombre = serializers.CharField(source='cargo.nombre', read_only=True)
    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True)

    class Meta:
        model = Funcionario
        fields = ['id', 'run', 'nombre', 'paterno', 'materno', 'nombre_completo', 'sexo', 'email', 'telefono',
                  'fecha_ingreso', 'cargo', 'cargo_nombre', 'delegacion', 'delegacion_nombre', 'foto', 'activo', 'creado']
        read_only_fields = ['creado']

    def validate_run(self, valor):
        validar_run(valor)
        valor = formatear_run(valor)
        if Funcionario.objects.filter(run=valor).exclude(pk=getattr(self.instance, 'pk', None)).exists():
            raise serializers.ValidationError('Ya existe un funcionario con ese RUN.')
        return valor

    def validate_telefono(self, valor):
        return validar_telefono(valor)

    def validate_fecha_ingreso(self, valor):
        if valor > timezone.localdate():
            raise serializers.ValidationError('La fecha de ingreso no puede ser futura.')
        if valor.year < 1970:
            raise serializers.ValidationError('La fecha de ingreso no es válida.')
        return valor

    def validate_foto(self, foto):
        if foto and hasattr(foto, 'size') and foto.size > 2 * 1024 * 1024:
            raise serializers.ValidationError('La foto no puede pesar más de 2 MB.')
        return foto

    def validate_delegacion(self, valor):
        actual = getattr(self.instance, 'delegacion_id', None)
        if not valor.activa and valor.pk != actual:
            raise serializers.ValidationError('La delegación está inactiva.')
        return valor


class FuncionarioPublicoSerializer(FuncionarioSerializer):
    """Vista pública del funcionario: sin RUN, sexo, correo, teléfono ni fecha de ingreso."""

    class Meta(FuncionarioSerializer.Meta):
        fields = ['id', 'nombre', 'paterno', 'materno', 'nombre_completo', 'cargo', 'cargo_nombre',
                  'delegacion', 'delegacion_nombre', 'foto', 'activo']


# ----------------------------------------------------------------------------- Transacción
class SeguimientoSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source='usuario.username', read_only=True, default=None)

    class Meta:
        model = Seguimiento
        fields = ['id', 'fecha', 'estado_anterior', 'estado_nuevo', 'observacion', 'usuario']


class AtencionSerializer(SerializadorProtegido):
    """Atención completa (Administrador). Los datos de contacto del vecino son sensibles."""
    campos_sensibles = ('vecino_run', 'vecino_telefono', 'vecino_email')

    delegacion_nombre = serializers.CharField(source='delegacion.nombre', read_only=True)
    servicio_nombre = serializers.CharField(source='servicio.nombre', read_only=True)
    funcionario_nombre = serializers.CharField(source='funcionario.nombre_completo', read_only=True)
    registrado_por = serializers.CharField(source='registrado_por.username', read_only=True, default=None)
    estado_nombre = serializers.CharField(source='get_estado_display', read_only=True)
    vencida = serializers.BooleanField(read_only=True)

    class Meta:
        model = Atencion
        fields = ['id', 'folio', 'fecha', 'delegacion', 'delegacion_nombre', 'servicio', 'servicio_nombre',
                  'funcionario', 'funcionario_nombre', 'prioridad', 'estado', 'estado_nombre', 'vencida',
                  'fecha_compromiso', 'vecino_run', 'vecino_nombre', 'vecino_telefono', 'vecino_email',
                  'descripcion', 'registrado_por', 'creado', 'actualizado']
        # El estado solo cambia con POST /atenciones/{id}/cambiar-estado/ (deja historial y valida transiciones)
        read_only_fields = ['folio', 'estado', 'fecha_compromiso', 'creado', 'actualizado']

    # --- validaciones por campo (mismas reglas que AtencionForm de la aplicación web)
    def validate_fecha(self, valor):
        hoy = timezone.localdate()
        if valor > hoy:
            raise serializers.ValidationError('La fecha de la atención no puede ser futura.')
        if valor < hoy - timedelta(days=30):
            raise serializers.ValidationError('Solo se pueden registrar atenciones de los últimos 30 días.')
        return valor

    def validate_vecino_run(self, valor):
        validar_run(valor)
        return formatear_run(valor)

    def validate_vecino_nombre(self, valor):
        valor = ' '.join(valor.split())
        if len(valor) < 5 or any(c.isdigit() for c in valor):
            raise serializers.ValidationError('Ingrese el nombre completo del vecino (sin números).')
        return valor

    def validate_vecino_telefono(self, valor):
        return validar_telefono(valor)

    def validate_descripcion(self, valor):
        valor = valor.strip()
        if len(valor) < 15:
            raise serializers.ValidationError('Describa la solicitud con al menos 15 caracteres.')
        return valor

    def _validar_activo(self, valor, campo, atributo, nombre):
        actual = getattr(self.instance, f'{campo}_id', None)
        if not getattr(valor, atributo) and valor.pk != actual:
            raise serializers.ValidationError(f'{nombre} está inactivo/a y no se puede usar.')
        return valor

    def validate_delegacion(self, valor):
        return self._validar_activo(valor, 'delegacion', 'activa', 'La delegación')

    def validate_servicio(self, valor):
        return self._validar_activo(valor, 'servicio', 'activo', 'El servicio')

    def validate_funcionario(self, valor):
        return self._validar_activo(valor, 'funcionario', 'activo', 'El funcionario')

    # --- reglas de negocio entre campos
    def validate(self, datos):
        actual = self.instance
        delegacion = datos.get('delegacion', getattr(actual, 'delegacion', None))
        funcionario = datos.get('funcionario', getattr(actual, 'funcionario', None))
        servicio = datos.get('servicio', getattr(actual, 'servicio', None))
        run = datos.get('vecino_run', getattr(actual, 'vecino_run', None))
        errores = {}
        # El responsable debe pertenecer a la delegación donde se atiende
        if delegacion and funcionario and funcionario.delegacion_id != delegacion.id:
            errores['funcionario'] = (f'{funcionario.nombre_completo} pertenece a {funcionario.delegacion}, '
                                      f'no a {delegacion}.')
        # Un vecino no puede tener dos solicitudes abiertas del mismo servicio
        if run and servicio:
            duplicada = (Atencion.objects.filter(vecino_run=run, servicio=servicio)
                         .exclude(estado__in=['RESUELTA', 'ANULADA'])
                         .exclude(pk=getattr(actual, 'pk', None)).first())
            if duplicada:
                errores['servicio'] = f'El vecino ya tiene abierta la atención {duplicada.folio} de este servicio.'
        if errores:
            raise serializers.ValidationError(errores)
        return datos


class AtencionPublicaSerializer(AtencionSerializer):
    """Vista operacional de la atención: sin RUN, teléfono ni correo del vecino."""

    class Meta(AtencionSerializer.Meta):
        fields = [c for c in AtencionSerializer.Meta.fields
                  if c not in ('vecino_run', 'vecino_telefono', 'vecino_email')]


class CambioEstadoSerializer(serializers.Serializer):
    estado_nuevo = serializers.ChoiceField(choices=estados, help_text='Estado destino (debe ser una transición permitida).')
    observacion = serializers.CharField(max_length=500, help_text='Qué se hizo o por qué cambia (mínimo 10 caracteres).')

    def validate_observacion(self, valor):
        valor = valor.strip()
        if len(valor) < 10:
            raise serializers.ValidationError('La observación debe tener al menos 10 caracteres.')
        return valor


class FiltroAtencionSerializer(serializers.Serializer):
    """Parámetros de consulta de GET /atenciones/ (para validar y documentar)."""
    q = serializers.CharField(required=False, help_text='Folio, RUN o nombre del vecino.')
    estado = serializers.ChoiceField(choices=estados, required=False)
    delegacion = serializers.IntegerField(required=False, help_text='ID de la delegación.')
    servicio = serializers.IntegerField(required=False, help_text='ID del servicio.')
    desde = serializers.DateField(required=False, help_text='Fecha mínima (AAAA-MM-DD).')
    hasta = serializers.DateField(required=False, help_text='Fecha máxima (AAAA-MM-DD).')


# ----------------------------------------------------------------------------- Perfil
class PerfilSerializer(serializers.Serializer):
    username = serializers.CharField()
    nombre = serializers.CharField()
    rol = serializers.CharField(help_text='Administrador, Supervisor o Administrativo.')
    permisos = serializers.ListField(child=serializers.CharField())
