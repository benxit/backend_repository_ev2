from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from atencionApp.choices import prioridades, estados, transiciones
from organizacionApp.models import Delegacion, Funcionario, Servicio
from organizacionApp.validadores import validar_run, formatear_run


# Transacción: Registro de Atención Ciudadana.
# Relaciona 4 entidades: Delegación + Servicio + Funcionario responsable + Usuario que registra.
class Atencion(models.Model):
    folio = models.CharField(max_length=20, unique=True, editable=False, verbose_name="Folio")
    fecha = models.DateField(default=timezone.localdate, verbose_name="Fecha de la Atención")
    delegacion = models.ForeignKey(Delegacion, on_delete=models.RESTRICT, related_name="atenciones", verbose_name="Delegación")
    servicio = models.ForeignKey(Servicio, on_delete=models.RESTRICT, related_name="atenciones", verbose_name="Servicio Solicitado")
    funcionario = models.ForeignKey(Funcionario, on_delete=models.RESTRICT, related_name="atenciones", verbose_name="Funcionario Responsable")
    vecino_run = models.CharField(max_length=12, validators=[validar_run], verbose_name="RUN del Vecino")
    vecino_nombre = models.CharField(max_length=150, verbose_name="Nombre del Vecino")
    vecino_telefono = models.CharField(max_length=15, default="", blank=True, verbose_name="Teléfono del Vecino")
    vecino_email = models.EmailField(max_length=150, null=True, blank=True, verbose_name="Correo del Vecino")
    descripcion = models.TextField(max_length=1000, verbose_name="Descripción de la Solicitud")
    prioridad = models.CharField(max_length=5, choices=prioridades, default='MEDIA', verbose_name="Prioridad")
    estado = models.CharField(max_length=10, choices=estados, default='INGRESADA', verbose_name="Estado")
    fecha_compromiso = models.DateField(editable=False, null=True, verbose_name="Fecha Comprometida")
    registrado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                       editable=False, related_name="atenciones_registradas", verbose_name="Registrado por")
    creado = models.DateTimeField(default=timezone.now, editable=False, verbose_name="Fecha de Creación")
    actualizado = models.DateTimeField(auto_now=True, verbose_name="Última Actualización")

    def save(self, *args, **kwargs):
        self.vecino_run = formatear_run(self.vecino_run)
        # La fecha comprometida sale del plazo del servicio solicitado
        if self.servicio_id and self.fecha:
            self.fecha_compromiso = self.fecha + timedelta(days=self.servicio.plazo_dias)
        super().save(*args, **kwargs)
        if not self.folio:
            # Folio correlativo por año: AT-2026-000001
            self.folio = f"AT-{self.fecha.year}-{self.pk:06d}"
            super().save(update_fields=['folio'])

    @property
    def cerrada(self):
        return self.estado in ('RESUELTA', 'ANULADA')

    @property
    def vencida(self):
        return not self.cerrada and self.fecha_compromiso is not None and self.fecha_compromiso < timezone.localdate()

    @property
    def estados_siguientes(self):
        nombres = dict(estados)
        return [(e, nombres[e]) for e in transiciones[self.estado]]

    def __str__(self):
        return f"{self.folio} - {self.vecino_nombre}"

    class Meta:
        db_table = "atenciones"
        verbose_name = "Atención"
        verbose_name_plural = "Atenciones"
        ordering = ["-fecha", "-id"]
        permissions = [
            ("cambiar_estado_atencion", "Puede cambiar el estado de una atención"),
            ("ver_todas_atencion", "Puede ver las atenciones de todos los usuarios"),
        ]


# Historial de la transacción: cada cambio de estado queda registrado con su autor y observación
class Seguimiento(models.Model):
    atencion = models.ForeignKey(Atencion, on_delete=models.CASCADE, related_name="seguimientos", verbose_name="Atención")
    fecha = models.DateTimeField(default=timezone.now, verbose_name="Fecha")
    estado_anterior = models.CharField(max_length=10, choices=estados, blank=True, verbose_name="Estado Anterior")
    estado_nuevo = models.CharField(max_length=10, choices=estados, verbose_name="Estado Nuevo")
    observacion = models.CharField(max_length=500, verbose_name="Observación")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, verbose_name="Usuario")

    def __str__(self):
        return f"{self.atencion.folio}: {self.estado_anterior or '-'} -> {self.estado_nuevo}"

    class Meta:
        db_table = "seguimientos"
        verbose_name = "Seguimiento"
        verbose_name_plural = "Seguimientos"
        ordering = ["fecha", "id"]
