from datetime import timedelta

from django import forms
from django.db.models import Q
from django.utils import timezone

from atencionApp.choices import estados
from atencionApp.models import Atencion
from organizacionApp.forms import validar_telefono
from organizacionApp.models import Delegacion, Funcionario, Servicio
from organizacionApp.validadores import formatear_run
from usuarios.forms import BootstrapMixin


class AtencionForm(BootstrapMixin, forms.ModelForm):
    """Formulario de la transacción: une Delegación + Servicio + Funcionario + datos del vecino."""

    class Meta:
        model = Atencion
        fields = ['fecha', 'delegacion', 'servicio', 'funcionario', 'prioridad',
                  'vecino_run', 'vecino_nombre', 'vecino_telefono', 'vecino_email', 'descripcion']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'vecino_run': forms.TextInput(attrs={'placeholder': '12.345.678-5'}),
            'vecino_nombre': forms.TextInput(attrs={'placeholder': 'Nombre completo del vecino'}),
            'vecino_telefono': forms.TextInput(attrs={'placeholder': '+56 9 1234 5678'}),
            'vecino_email': forms.EmailInput(attrs={'placeholder': 'correo@ejemplo.cl'}),
            'descripcion': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Describa la solicitud o problema del vecino'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo se pueden usar registros activos (al editar se conserva el valor actual aunque se haya desactivado)
        actual = self.instance if self.instance.pk else None
        self.fields['delegacion'].queryset = Delegacion.objects.filter(
            Q(activa=True) | Q(pk=actual.delegacion_id if actual else None))
        self.fields['servicio'].queryset = Servicio.objects.filter(
            Q(activo=True) | Q(pk=actual.servicio_id if actual else None))
        self.fields['funcionario'].queryset = Funcionario.objects.filter(
            Q(activo=True) | Q(pk=actual.funcionario_id if actual else None)).select_related('delegacion')
        for campo, texto in [('delegacion', 'Seleccione la delegación'), ('servicio', 'Seleccione el servicio'),
                             ('funcionario', 'Seleccione el funcionario responsable')]:
            self.fields[campo].empty_label = texto
        self.fields['funcionario'].label_from_instance = lambda f: f"{f.nombre_completo} ({f.delegacion})"

    def clean_fecha(self):
        fecha = self.cleaned_data['fecha']
        hoy = timezone.localdate()
        if fecha > hoy:
            raise forms.ValidationError("La fecha de la atención no puede ser futura.")
        if fecha < hoy - timedelta(days=30):
            raise forms.ValidationError("Solo se pueden registrar atenciones de los últimos 30 días.")
        return fecha

    def clean_vecino_run(self):
        return formatear_run(self.cleaned_data['vecino_run'])

    def clean_vecino_nombre(self):
        nombre = " ".join(self.cleaned_data['vecino_nombre'].split())
        if len(nombre) < 5 or any(c.isdigit() for c in nombre):
            raise forms.ValidationError("Ingrese el nombre completo del vecino (sin números).")
        return nombre

    def clean_vecino_telefono(self):
        return validar_telefono(self.cleaned_data.get('vecino_telefono', ''))

    def clean_descripcion(self):
        descripcion = self.cleaned_data['descripcion'].strip()
        if len(descripcion) < 15:
            raise forms.ValidationError("Describa la solicitud con al menos 15 caracteres.")
        return descripcion

    def clean(self):
        datos = super().clean()
        delegacion, funcionario = datos.get('delegacion'), datos.get('funcionario')
        # Regla de negocio: el responsable debe pertenecer a la delegación donde se atiende
        if delegacion and funcionario and funcionario.delegacion_id != delegacion.id:
            self.add_error('funcionario', f"{funcionario.nombre_completo} pertenece a {funcionario.delegacion}, "
                                          f"no a {delegacion}.")
        # Regla de negocio: un vecino no puede tener dos solicitudes abiertas del mismo servicio
        run, servicio = datos.get('vecino_run'), datos.get('servicio')
        if run and servicio:
            duplicada = Atencion.objects.filter(vecino_run=run, servicio=servicio).exclude(
                estado__in=['RESUELTA', 'ANULADA']).exclude(pk=self.instance.pk).first()
            if duplicada:
                self.add_error('servicio', f"El vecino ya tiene abierta la atención {duplicada.folio} de este servicio.")
        return datos


class SeguimientoForm(BootstrapMixin, forms.Form):
    """Cambio de estado de una atención: solo ofrece los estados permitidos desde el actual."""
    estado_nuevo = forms.ChoiceField(label="Nuevo estado")
    observacion = forms.CharField(label="Observación", max_length=500,
                                  widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Qué se hizo o por qué cambia el estado'}))

    def __init__(self, *args, atencion=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.atencion = atencion
        self.fields['estado_nuevo'].choices = [('', 'Seleccione')] + atencion.estados_siguientes

    def clean_observacion(self):
        obs = self.cleaned_data['observacion'].strip()
        if len(obs) < 10:
            raise forms.ValidationError("La observación debe tener al menos 10 caracteres.")
        return obs


class FiltroAtencionForm(BootstrapMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False,
                        widget=forms.TextInput(attrs={'placeholder': 'Folio, RUN o nombre del vecino'}))
    estado = forms.ChoiceField(label="Estado", required=False, choices=[('', 'Todos')] + list(estados))
    delegacion = forms.ModelChoiceField(label="Delegación", required=False, queryset=Delegacion.objects.all(), empty_label="Todas")
    servicio = forms.ModelChoiceField(label="Servicio", required=False, queryset=Servicio.objects.all(), empty_label="Todos")
    desde = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    hasta = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={'type': 'date'}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():  # filtros compactos
            campo.widget.attrs['class'] = campo.widget.attrs['class'].replace('form-control', 'form-control form-control-sm') \
                .replace('form-select', 'form-select form-select-sm')
            campo.widget.attrs.pop('required', None)
