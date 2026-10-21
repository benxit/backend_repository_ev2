from django.db import models
from django.utils import timezone
from organizacionApp.choices import sexos, sectores, tipos_servicio
from organizacionApp.validadores import validar_run, formatear_run
import os


# Mantenedor 1: Delegaciones municipales (unidades territoriales)
class Delegacion(models.Model):
    nombre = models.CharField(max_length=100, unique=True, verbose_name="Nombre de la Delegación")
    sector = models.CharField(max_length=15, choices=sectores, default='URBANO', verbose_name="Sector")
    direccion = models.CharField(max_length=200, default="", blank=True, verbose_name="Dirección")
    telefono = models.CharField(max_length=20, default="", blank=True, verbose_name="Teléfono")
    activa = models.BooleanField(default=True, verbose_name="Activa")
    creado = models.DateTimeField(default=timezone.now, verbose_name="Fecha de Creación")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "delegaciones"
        verbose_name = "Delegación"
        verbose_name_plural = "Delegaciones"
        ordering = ["nombre"]


# Mantenedor 2: Cargos de los funcionarios
class Cargo(models.Model):
    nombre = models.CharField(max_length=100, unique=True, verbose_name="Nombre del Cargo")
    descripcion = models.CharField(max_length=200, default="", blank=True, verbose_name="Descripción del Cargo")
    creado = models.DateTimeField(default=timezone.now, verbose_name="Fecha de Creación")

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = "cargos"
        verbose_name = "Cargo"
        verbose_name_plural = "Cargos"
        ordering = ["nombre"]


# Mantenedor 3: Catálogo de servicios que entrega la municipalidad
class Servicio(models.Model):
    codigo = models.CharField(max_length=10, unique=True, verbose_name="Código")
    nombre = models.CharField(max_length=150, verbose_name="Nombre del Servicio")
    tipo = models.CharField(max_length=20, choices=tipos_servicio, default='SOCIAL', verbose_name="Tipo de Servicio")
    plazo_dias = models.PositiveSmallIntegerField(default=10, verbose_name="Plazo de respuesta (días)")
    descripcion = models.CharField(max_length=250, default="", blank=True, verbose_name="Descripción")
    activo = models.BooleanField(default=True, verbose_name="Activo")
    creado = models.DateTimeField(default=timezone.now, verbose_name="Fecha de Creación")

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"

    class Meta:
        db_table = "servicios"
        verbose_name = "Servicio"
        verbose_name_plural = "Servicios"
        ordering = ["codigo"]


# Mantenedor 4: Funcionarios (equivalente al Empleado del ejemplo, con foto)
class Funcionario(models.Model):
    run = models.CharField(max_length=12, unique=True, validators=[validar_run], verbose_name="RUN")
    nombre = models.CharField(max_length=100, verbose_name="Nombre")
    paterno = models.CharField(max_length=100, verbose_name="Apellido Paterno")
    materno = models.CharField(max_length=100, null=True, blank=True, verbose_name="Apellido Materno")
    sexo = models.CharField(max_length=1, default='O', choices=sexos, verbose_name="Género")
    email = models.EmailField(max_length=150, null=True, blank=True, verbose_name="Correo")
    telefono = models.CharField(max_length=15, default="", blank=True, verbose_name="Teléfono")
    fecha_ingreso = models.DateField(default=timezone.localdate, verbose_name="Fecha de Ingreso")
    # RESTRICT: no se puede borrar un cargo o una delegación que tenga funcionarios asociados
    cargo = models.ForeignKey(Cargo, on_delete=models.RESTRICT, verbose_name="Cargo del Funcionario")
    delegacion = models.ForeignKey(Delegacion, on_delete=models.RESTRICT, verbose_name="Delegación")
    activo = models.BooleanField(default=True, verbose_name="Activo")
    creado = models.DateTimeField(default=timezone.now, verbose_name="Fecha de Creación")

    def generar_nombre(instance, filename):
        extension = os.path.splitext(filename)[1][1:].lower()  # png
        ruta = "funcionarios"  # /funcionarios/?????.png
        fecha = timezone.now().strftime("%d%m%Y%H%M%S%f")  # 21102026085032123456
        return os.path.join(ruta, f"{fecha}.{extension}")

    # Asignamos la función generar_nombre al atributo foto del modelo Funcionario
    foto = models.ImageField(upload_to=generar_nombre, null=True, blank=True,
                             default="funcionarios/usuario.png", verbose_name="Foto del Funcionario")

    def save(self, *args, **kwargs):
        # Guardamos el RUN siempre con el mismo formato: 12.345.678-5
        self.run = formatear_run(self.run)
        super().save(*args, **kwargs)

    @property
    def nombre_completo(self):
        return " ".join(p for p in [self.nombre, self.paterno, self.materno] if p)

    def __str__(self):
        return self.nombre_completo

    class Meta:
        db_table = "funcionarios"
        verbose_name = "Funcionario"
        verbose_name_plural = "Funcionarios"
        ordering = ["nombre", "paterno", "materno"]
