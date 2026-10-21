from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm, PasswordChangeForm, PasswordResetForm, SetPasswordForm,
)
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password

from usuarios.roles import ROLES, rol_de


class BootstrapMixin:
    """Agrega las clases de Bootstrap a cada campo (form-control, form-select, form-check-input)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre, campo in self.fields.items():
            w = campo.widget
            if isinstance(w, (forms.CheckboxInput,)):
                clase = 'form-check-input'
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                clase = 'form-select'
            else:
                clase = 'form-control'
            w.attrs['class'] = (w.attrs.get('class', '') + ' ' + clase).strip()
            if campo.required:
                w.attrs.setdefault('required', 'required')


# ---------------------------------------------------------------- Inicio de sesión y contraseñas

class LoginForm(BootstrapMixin, AuthenticationForm):
    username = forms.CharField(label="Usuario", widget=forms.TextInput(
        attrs={'placeholder': 'Ingrese su usuario', 'autofocus': True, 'autocomplete': 'username'}))
    password = forms.CharField(label="Contraseña", strip=False, widget=forms.PasswordInput(
        attrs={'placeholder': 'Ingrese su contraseña', 'autocomplete': 'current-password'}))

    error_messages = {
        'invalid_login': "Usuario o contraseña incorrectos.",
        'inactive': "Esta cuenta está desactivada. Contacte al administrador.",
    }


class RecuperarPasswordForm(BootstrapMixin, PasswordResetForm):
    email = forms.EmailField(label="Correo electrónico", max_length=254, widget=forms.EmailInput(
        attrs={'placeholder': 'correo@ejemplo.cl', 'autocomplete': 'email'}))


class NuevaPasswordForm(BootstrapMixin, SetPasswordForm):
    pass


class CambiarPasswordForm(BootstrapMixin, PasswordChangeForm):
    pass


# ---------------------------------------------------------------- Gestión de usuarios (solo Administrador)

class UsuarioForm(BootstrapMixin, forms.ModelForm):
    """Crear / modificar usuarios y asignarles su perfil (grupo)."""
    perfil = forms.ChoiceField(label="Perfil", choices=[('', 'Seleccione un perfil')] + [(r, r) for r in ROLES])
    password1 = forms.CharField(label="Contraseña", required=False, strip=False,
                                widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    password2 = forms.CharField(label="Repetir contraseña", required=False, strip=False,
                                widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_active']
        labels = {
            'username': 'Usuario', 'first_name': 'Nombre', 'last_name': 'Apellidos',
            'email': 'Correo electrónico', 'is_active': 'Cuenta activa',
        }
        help_texts = {'username': 'Solo letras, números y @ . + - _'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True  # necesario para recuperar la contraseña
        self.fields['email'].widget.attrs['required'] = 'required'
        if self.instance.pk:
            self.fields['perfil'].initial = rol_de(self.instance)
            self.fields['password1'].help_text = 'Déjala en blanco para mantener la contraseña actual.'
        else:
            self.fields['password1'].required = True
            self.fields['password2'].required = True
            self.fields['is_active'].initial = True

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un usuario con ese correo.")
        return email

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get('password1'), datos.get('password2')
        if p1 or p2:
            if p1 != p2:
                self.add_error('password2', "Las contraseñas no coinciden.")
            else:
                # Valida con las mismas reglas de settings.AUTH_PASSWORD_VALIDATORS
                usuario = self.instance if self.instance.pk else User(
                    username=datos.get('username', ''), email=datos.get('email', ''),
                    first_name=datos.get('first_name', ''), last_name=datos.get('last_name', ''))
                try:
                    validate_password(p1, usuario)
                except forms.ValidationError as e:
                    self.add_error('password1', e)
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        if self.cleaned_data.get('password1'):
            usuario.set_password(self.cleaned_data['password1'])
        if commit:
            usuario.save()
            grupo = Group.objects.get(name=self.cleaned_data['perfil'])
            usuario.groups.set([grupo])
        return usuario
