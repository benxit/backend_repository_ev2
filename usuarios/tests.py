"""Pruebas de autenticación, perfiles, dashboards, gestión de usuarios y recuperación de contraseña."""
import re

from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from usuarios.roles import ADMINISTRADOR, ADMINISTRATIVO, SUPERVISOR
from usuarios.servicios import sincronizar_roles

CLAVE = 'LaSerena2026'


class BaseUsuarios(TestCase):
    @classmethod
    def setUpTestData(cls):
        sincronizar_roles()
        cls.admin = cls.crear('admin', ADMINISTRADOR)
        cls.supervisor = cls.crear('supervisor', SUPERVISOR)
        cls.administrativo = cls.crear('administrativo', ADMINISTRATIVO)

    @classmethod
    def crear(cls, username, rol):
        u = User.objects.create_user(username, f'{username}@test.cl', CLAVE, first_name=username.title())
        u.groups.add(Group.objects.get(name=rol))
        return u


class LoginTest(BaseUsuarios):
    def test_login_correcto_lleva_al_dashboard(self):
        r = self.client.post(reverse('login'), {'username': 'admin', 'password': CLAVE})
        self.assertRedirects(r, reverse('dashboard'))

    def test_login_incorrecto(self):
        r = self.client.post(reverse('login'), {'username': 'admin', 'password': 'malamala1'})
        self.assertContains(r, 'Usuario o contraseña incorrectos')

    def test_usuario_sin_perfil_no_entra(self):
        User.objects.create_user('sinperfil', 'x@test.cl', CLAVE)
        r = self.client.post(reverse('login'), {'username': 'sinperfil', 'password': CLAVE}, follow=True)
        self.assertContains(r, 'no tiene un perfil asignado')
        self.assertFalse(r.wsgi_request.user.is_authenticated)

    def test_vistas_protegidas_piden_login(self):
        for nombre in ['dashboard', 'usuarios', 'delegaciones', 'atenciones', 'atencion_add']:
            r = self.client.get(reverse(nombre))
            self.assertRedirects(r, f"{reverse('login')}?next={reverse(nombre)}", msg_prefix=nombre)

    def test_logout_solo_por_post(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('logout')), reverse('login'))
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)

    def test_next_externo_no_se_sigue(self):
        r = self.client.post(reverse('login') + '?next=//sitio-malo.com', {'username': 'admin', 'password': CLAVE})
        self.assertRedirects(r, reverse('dashboard'))


class DashboardTest(BaseUsuarios):
    def test_cada_perfil_ve_su_panel(self):
        casos = [(self.admin, 'usuarios/dashboard_admin.html'),
                 (self.supervisor, 'usuarios/dashboard_supervisor.html'),
                 (self.administrativo, 'usuarios/dashboard_administrativo.html')]
        for usuario, plantilla in casos:
            self.client.force_login(usuario)
            self.assertTemplateUsed(self.client.get(reverse('dashboard')), plantilla)

    def test_menu_segun_perfil(self):
        self.client.force_login(self.administrativo)
        r = self.client.get(reverse('dashboard'))
        self.assertNotContains(r, reverse('usuarios'))
        self.assertNotContains(r, reverse('delegaciones'))
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('dashboard')), reverse('usuarios'))


class GestionUsuariosTest(BaseUsuarios):
    def datos(self, **extra):
        d = {'username': 'nuevo', 'first_name': 'Nuevo', 'last_name': 'Usuario', 'email': 'nuevo@test.cl',
             'perfil': SUPERVISOR, 'is_active': 'on', 'password1': 'Municipal2026', 'password2': 'Municipal2026'}
        d.update(extra)
        return d

    def test_solo_admin_gestiona_usuarios(self):
        for u in (self.supervisor, self.administrativo):
            self.client.force_login(u)
            self.assertEqual(self.client.get(reverse('usuarios')).status_code, 403)
            self.assertEqual(self.client.post(reverse('usuario_add'), self.datos()).status_code, 403)

    def test_crear_usuario_y_asignar_grupo(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('usuario_add'), self.datos())
        self.assertRedirects(r, reverse('usuarios'))
        nuevo = User.objects.get(username='nuevo')
        self.assertEqual(list(nuevo.groups.values_list('name', flat=True)), [SUPERVISOR])
        self.assertTrue(nuevo.check_password('Municipal2026'))

    def test_validaciones_al_crear(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('usuario_add'), self.datos(password2='OtraClave2026', email='admin@test.cl'))
        self.assertContains(r, 'Las contraseñas no coinciden')
        self.assertContains(r, 'Ya existe un usuario con ese correo')
        r = self.client.post(reverse('usuario_add'), self.datos(password1='12345678', password2='12345678'))
        self.assertFalse(User.objects.filter(username='nuevo').exists())

    def test_modificar_cambia_perfil_sin_tocar_clave(self):
        self.client.force_login(self.admin)
        u = self.supervisor
        r = self.client.post(reverse('modificar_usuario', args=[u.id]), self.datos(
            username=u.username, email=u.email, perfil=ADMINISTRATIVO, password1='', password2=''))
        self.assertRedirects(r, reverse('usuarios'))
        u.refresh_from_db()
        self.assertEqual(u.groups.get().name, ADMINISTRATIVO)
        self.assertTrue(u.check_password(CLAVE))

    def test_admin_no_se_quita_su_perfil_ni_se_elimina(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('modificar_usuario', args=[self.admin.id]), self.datos(
            username='admin', email='admin@test.cl', perfil=SUPERVISOR, password1='', password2=''))
        self.assertContains(r, 'No puedes desactivarte')
        self.client.post(reverse('eliminar_usuario', args=[self.admin.id]))
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_eliminar_usuario(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('eliminar_usuario', args=[self.administrativo.id])).status_code, 200)
        self.client.post(reverse('eliminar_usuario', args=[self.administrativo.id]))
        self.assertFalse(User.objects.filter(username='administrativo').exists())

    def test_busqueda_de_usuarios(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('usuarios'), {'q': 'super'})
        self.assertContains(r, 'supervisor')
        self.assertNotContains(r, 'administrativo@test.cl')


@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class RecuperarPasswordTest(BaseUsuarios):
    def test_flujo_completo(self):
        # 1) Solicitar la recuperación por correo
        r = self.client.post(reverse('password_reset'), {'email': 'supervisor@test.cl'})
        self.assertRedirects(r, reverse('password_reset_done'))
        # 2) Se envía el correo con el enlace (token seguro)
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, ['supervisor@test.cl'])
        enlace = re.search(r'http://testserver(/recuperar/[^/\s]+/[^/\s]+/)', correo.body).group(1)
        # 3) Abrir el enlace: el token se valida y Django redirige al formulario
        r = self.client.get(enlace, follow=True)
        self.assertTrue(r.context['validlink'])
        # 4) Nueva contraseña
        r = self.client.post(r.redirect_chain[-1][0], {'new_password1': 'NuevaClave2026', 'new_password2': 'NuevaClave2026'})
        self.assertRedirects(r, reverse('password_reset_complete'))
        # 5) Acceso exitoso con la nueva contraseña
        r = self.client.post(reverse('login'), {'username': 'supervisor', 'password': 'NuevaClave2026'})
        self.assertRedirects(r, reverse('dashboard'))
        # El enlace ya no sirve una segunda vez
        self.client.logout()
        self.assertFalse(self.client.get(enlace, follow=True).context['validlink'])

    def test_correo_desconocido_no_revela_nada(self):
        r = self.client.post(reverse('password_reset'), {'email': 'nadie@test.cl'})
        self.assertRedirects(r, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)

    def test_token_invalido(self):
        r = self.client.get('/recuperar/MQ/token-falso/', follow=True)
        self.assertContains(r, 'Enlace inválido o vencido')


class CambiarPasswordTest(BaseUsuarios):
    def test_cambiar_password_mantiene_sesion(self):
        self.client.force_login(self.administrativo)
        r = self.client.post(reverse('cambiar_password'), {
            'old_password': CLAVE, 'new_password1': 'OtraClave2026', 'new_password2': 'OtraClave2026'})
        self.assertRedirects(r, reverse('dashboard'))
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
