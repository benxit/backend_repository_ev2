"""Pruebas de los mantenedores: CRUD completo, búsqueda, validaciones y permisos por perfil."""
from django.core.exceptions import ValidationError
from django.urls import reverse

from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from organizacionApp.validadores import formatear_run, validar_run
from usuarios.tests import BaseUsuarios


class ValidadoresTest(BaseUsuarios):
    def test_run(self):
        validar_run('12.345.678-5')
        validar_run('123456785')
        with self.assertRaises(ValidationError):
            validar_run('12.345.678-9')
        self.assertEqual(formatear_run('123456785'), '12.345.678-5')


class BaseOrg(BaseUsuarios):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.deleg = Delegacion.objects.create(nombre='Centro')
        cls.otra = Delegacion.objects.create(nombre='Rural', sector='RURAL')
        cls.cargo = Cargo.objects.create(nombre='Gestor Social')
        cls.servicio = Servicio.objects.create(codigo='SOC-01', nombre='Orientación', plazo_dias=5)


class CrudDelegacionTest(BaseOrg):
    def test_crud_completo(self):
        self.client.force_login(self.admin)
        # Crear
        r = self.client.post(reverse('delegacion_add'), {'nombre': 'La Pampa', 'sector': 'URBANO', 'activa': 'on'})
        self.assertRedirects(r, reverse('delegaciones'))
        d = Delegacion.objects.get(nombre='La Pampa')
        # Listar y buscar
        r = self.client.get(reverse('delegaciones'), {'q': 'pampa'})
        self.assertContains(r, 'La Pampa')
        self.assertNotContains(r, 'Rural</td>')
        # Modificar
        r = self.client.post(reverse('modificar_delegacion', args=[d.id]), {'nombre': 'La Pampa Alta', 'sector': 'URBANO'})
        self.assertRedirects(r, reverse('delegaciones'))
        d.refresh_from_db()
        self.assertEqual(d.nombre, 'La Pampa Alta')
        self.assertFalse(d.activa)
        # Eliminar
        self.client.post(reverse('eliminar_delegacion', args=[d.id]))
        self.assertFalse(Delegacion.objects.filter(pk=d.id).exists())

    def test_nombre_duplicado(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('delegacion_add'), {'nombre': 'centro', 'sector': 'URBANO'})
        self.assertContains(r, 'Ya existe una delegación con ese nombre')

    def test_no_se_elimina_si_tiene_funcionarios(self):
        Funcionario.objects.create(run='12.345.678-5', nombre='Ana', paterno='Rojas', cargo=self.cargo, delegacion=self.deleg)
        self.client.force_login(self.admin)
        r = self.client.post(reverse('eliminar_delegacion', args=[self.deleg.id]), follow=True)
        self.assertContains(r, 'tiene registros asociados')
        self.assertTrue(Delegacion.objects.filter(pk=self.deleg.id).exists())


class CrudCargoTest(BaseOrg):
    def test_crud_completo(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('cargo_add'), {'nombre': 'Inspector', 'descripcion': 'Fiscaliza'})
        c = Cargo.objects.get(nombre='Inspector')
        self.assertContains(self.client.get(reverse('cargos'), {'q': 'fiscal'}), 'Inspector')
        self.client.post(reverse('modificar_cargo', args=[c.id]), {'nombre': 'Inspector Municipal', 'descripcion': ''})
        c.refresh_from_db()
        self.assertEqual(c.nombre, 'Inspector Municipal')
        self.client.post(reverse('eliminar_cargo', args=[c.id]))
        self.assertFalse(Cargo.objects.filter(pk=c.id).exists())

    def test_nombre_muy_corto(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.post(reverse('cargo_add'), {'nombre': 'ab'}), 'al menos 3 caracteres')


class CrudServicioTest(BaseOrg):
    def test_crud_y_validaciones(self):
        self.client.force_login(self.supervisor)
        r = self.client.post(reverse('servicio_add'), {'codigo': 'inf-01', 'nombre': 'Alumbrado', 'tipo': 'INFRAESTRUCTURA', 'plazo_dias': 7, 'activo': 'on'})
        self.assertRedirects(r, reverse('servicios'))
        s = Servicio.objects.get(codigo='INF-01')  # se guarda en mayúsculas
        self.assertContains(self.client.get(reverse('servicios'), {'tipo': 'INFRAESTRUCTURA'}), 'Alumbrado')
        r = self.client.post(reverse('servicio_add'), {'codigo': 'X1', 'nombre': 'Malo', 'tipo': 'SOCIAL', 'plazo_dias': 200})
        self.assertContains(r, 'Formato de código')
        self.assertContains(r, 'entre 1 y 90 días')
        self.client.post(reverse('modificar_servicio', args=[s.id]), {'codigo': 'INF-01', 'nombre': 'Alumbrado público', 'tipo': 'INFRAESTRUCTURA', 'plazo_dias': 5})
        s.refresh_from_db()
        self.assertEqual(s.plazo_dias, 5)


class CrudFuncionarioTest(BaseOrg):
    def datos(self, **extra):
        d = {'run': '123456785', 'nombre': 'Matías', 'paterno': 'Araya', 'materno': '', 'sexo': 'M',
             'email': 'matias@laserena.cl', 'telefono': '+56 9 1234 5678', 'fecha_ingreso': '2024-03-01',
             'cargo': self.cargo.id, 'delegacion': self.deleg.id, 'activo': 'on'}
        d.update(extra)
        return d

    def test_crud_completo(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(reverse('funcionario_add'), self.datos()), reverse('funcionarios'))
        f = Funcionario.objects.get()
        self.assertEqual(f.run, '12.345.678-5')
        self.assertContains(self.client.get(reverse('funcionarios'), {'q': 'araya'}), 'Matías Araya')
        self.client.post(reverse('modificar_funcionario', args=[f.id]), self.datos(run=f.run, delegacion=self.otra.id))
        f.refresh_from_db()
        self.assertEqual(f.delegacion, self.otra)
        self.client.post(reverse('eliminar_funcionario', args=[f.id]))
        self.assertFalse(Funcionario.objects.exists())

    def test_validaciones(self):
        self.client.force_login(self.admin)
        r = self.client.post(reverse('funcionario_add'), self.datos(run='12.345.678-9', telefono='abc', fecha_ingreso='2999-01-01'))
        self.assertContains(r, 'dígito verificador')
        self.assertContains(r, 'Teléfono inválido')
        self.assertContains(r, 'no puede ser futura')
        self.client.post(reverse('funcionario_add'), self.datos())
        self.assertContains(self.client.post(reverse('funcionario_add'), self.datos(email='otro@x.cl')), 'Ya existe un funcionario con ese RUN')


class PermisosMantenedoresTest(BaseOrg):
    def test_supervisor_lee_pero_no_elimina(self):
        self.client.force_login(self.supervisor)
        self.assertEqual(self.client.get(reverse('delegaciones')).status_code, 200)
        self.assertEqual(self.client.get(reverse('delegacion_add')).status_code, 403)
        self.assertEqual(self.client.post(reverse('eliminar_servicio', args=[self.servicio.id])).status_code, 403)
        self.assertTrue(Servicio.objects.filter(pk=self.servicio.id).exists())
        self.assertEqual(self.client.get(reverse('funcionario_add')).status_code, 200)

    def test_administrativo_solo_consulta(self):
        self.client.force_login(self.administrativo)
        self.assertEqual(self.client.get(reverse('funcionarios')).status_code, 200)
        self.assertEqual(self.client.get(reverse('servicios')).status_code, 200)
        for nombre in ['delegaciones', 'cargos', 'funcionario_add', 'servicio_add']:
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 403, nombre)
        r = self.client.get(reverse('servicios'))
        self.assertNotContains(r, reverse('modificar_servicio', args=[self.servicio.id]))
        self.assertContains(r, 'Solo lectura')
