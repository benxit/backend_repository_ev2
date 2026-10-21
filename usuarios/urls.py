from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from usuarios import views as vusuarios
from usuarios.forms import NuevaPasswordForm, RecuperarPasswordForm

urlpatterns = [
    path('dashboard/', vusuarios.dashboard, name='dashboard'),
    path('salir/', vusuarios.logout_view, name='logout'),
    path('cambiar-password/', vusuarios.cambiar_password, name='cambiar_password'),

    # Gestión de usuarios (Administrador)
    path('usuarios/', vusuarios.listar_usuarios, name='usuarios'),
    path('usuarios/crear/', vusuarios.crear_usuario, name='usuario_add'),
    path('usuarios/modificar/<int:id>/', vusuarios.modificar_usuario, name='modificar_usuario'),
    path('usuarios/eliminar/<int:id>/', vusuarios.eliminar_usuario, name='eliminar_usuario'),

    # Recuperación de contraseña por correo (vistas de Django con nuestros templates)
    # 1) pedir el correo -> 2) aviso "revisa tu correo" -> 3) enlace con token -> 4) confirmación
    path('recuperar/', auth_views.PasswordResetView.as_view(
        template_name='registration/recuperar.html',
        email_template_name='registration/correo_recuperacion.txt',
        html_email_template_name='registration/correo_recuperacion.html',
        subject_template_name='registration/correo_asunto.txt',
        form_class=RecuperarPasswordForm,
        success_url=reverse_lazy('password_reset_done'),
    ), name='password_reset'),
    path('recuperar/enviado/', auth_views.PasswordResetDoneView.as_view(
        template_name='registration/recuperar_enviado.html',
    ), name='password_reset_done'),
    path('recuperar/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/recuperar_confirmar.html',
        form_class=NuevaPasswordForm,
        success_url=reverse_lazy('password_reset_complete'),
    ), name='password_reset_confirm'),
    path('recuperar/listo/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/recuperar_listo.html',
    ), name='password_reset_complete'),
]
