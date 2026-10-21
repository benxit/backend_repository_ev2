import re

from django import forms
from django.db.models import Q
from django.utils import timezone

from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from usuarios.forms import BootstrapMixin

def validar_telefono(valor):
    """Acepta +56 9 1234 5678, 912345678, 51 220 0000, etc.: solo dígitos, espacios y '+', de 8 a 12 dígitos."""
    valor = (valor or '').strip()
    if valor and (not re.fullmatch(r'\+?[\d\s]+', valor) or not 8 <= len(re.sub(r'\D', '', valor)) <= 12):
        raise forms.ValidationError("Teléfono inválido. Ejemplo: +56 9 1234 5678")
    return valor


class DelegacionForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Delegacion
        exclude = ['creado']
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Las Compañías'}),
            'direccion': forms.TextInput(attrs={'placeholder': 'Ej: Av. Principal 123'}),
            'telefono': forms.TextInput(attrs={'placeholder': '+56 51 220 0000'}),
        }

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data['nombre'].split())
        if Delegacion.objects.filter(nombre__iexact=nombre).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe una delegación con ese nombre.")
        return nombre

    def clean_telefono(self):
        return validar_telefono(self.cleaned_data.get('telefono', ''))


class CargoForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Cargo
        exclude = ['creado']
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Gestor Social'}),
            'descripcion': forms.TextInput(attrs={'placeholder': 'Funciones principales del cargo'}),
        }

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data['nombre'].split())
        if len(nombre) < 3:
            raise forms.ValidationError("El nombre debe tener al menos 3 caracteres.")
        if Cargo.objects.filter(nombre__iexact=nombre).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un cargo con ese nombre.")
        return nombre


class ServicioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Servicio
        exclude = ['creado']
        widgets = {
            'codigo': forms.TextInput(attrs={'placeholder': 'Ej: SOC-01'}),
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej: Orientación en subsidios'}),
            'plazo_dias': forms.NumberInput(attrs={'min': 1, 'max': 90}),
            'descripcion': forms.TextInput(),
        }

    def clean_codigo(self):
        codigo = self.cleaned_data['codigo'].strip().upper()
        if not re.match(r'^[A-Z]{2,4}-\d{2,3}$', codigo):
            raise forms.ValidationError("Formato de código: 2 a 4 letras, guion y 2 a 3 números (ej: SOC-01).")
        if Servicio.objects.filter(codigo=codigo).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un servicio con ese código.")
        return codigo

    def clean_plazo_dias(self):
        plazo = self.cleaned_data['plazo_dias']
        if plazo < 1 or plazo > 90:
            raise forms.ValidationError("El plazo debe estar entre 1 y 90 días.")
        return plazo


class FuncionarioForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Funcionario
        exclude = ['creado']
        widgets = {
            'run': forms.TextInput(attrs={'placeholder': '12.345.678-5'}),
            'nombre': forms.TextInput(attrs={'placeholder': 'Ingrese su nombre'}),
            'paterno': forms.TextInput(attrs={'placeholder': 'Ingrese su apellido paterno'}),
            'materno': forms.TextInput(attrs={'placeholder': 'Ingrese su apellido materno'}),
            'email': forms.EmailInput(attrs={'placeholder': 'nombre@laserena.cl'}),
            'telefono': forms.TextInput(attrs={'placeholder': '+56 9 1234 5678'}),
            'fecha_ingreso': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'foto': forms.FileInput(attrs={'accept': 'image/*'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Para asignar solo se ofrecen delegaciones activas (se conserva la actual al editar)
        actual = self.instance.delegacion_id if self.instance.pk else None
        self.fields['delegacion'].queryset = Delegacion.objects.filter(Q(activa=True) | Q(pk=actual))
        self.fields['delegacion'].empty_label = "Seleccione una delegación"
        self.fields['cargo'].empty_label = "Seleccione un cargo"

    def clean_run(self):
        from organizacionApp.validadores import formatear_run
        run = formatear_run(self.cleaned_data['run'])
        if Funcionario.objects.filter(run=run).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un funcionario con ese RUN.")
        return run

    def clean_fecha_ingreso(self):
        fecha = self.cleaned_data['fecha_ingreso']
        if fecha > timezone.localdate():
            raise forms.ValidationError("La fecha de ingreso no puede ser futura.")
        if fecha.year < 1970:
            raise forms.ValidationError("La fecha de ingreso no es válida.")
        return fecha

    def clean_telefono(self):
        return validar_telefono(self.cleaned_data.get('telefono', ''))

    def clean_foto(self):
        foto = self.cleaned_data.get('foto')
        if foto and hasattr(foto, 'size') and foto.size > 2 * 1024 * 1024:
            raise forms.ValidationError("La foto no puede pesar más de 2 MB.")
        return foto
