"""Pruebas de la transacción: registro de atención, validaciones, seguimiento de estados y alcance por perfil."""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from atencionApp.models import Atencion, Seguimiento
from organizacionApp.models import Funcionario
from organizacionApp.tests import BaseOrg


class BaseAtencion(BaseOrg):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.func = Funcionario.objects.create(run='12.345.678-5', nombre='Ana', paterno='Rojas', cargo=cls.cargo, delegacion=cls.deleg)
        cls.func_rural = Funcionario.objects.create(run='11.111.111-1', nombre='Luis', paterno='Vega', cargo=cls.cargo, delegacion=cls.otra)
        cls.hoy = timezone.localdate()

    def datos(self, **extra):
        d = {'fecha': self.hoy.isoformat(), 'delegacion': self.deleg.id, 'servicio': self.servicio.id,
             'funcionario': self.func.id, 'prioridad': 'MEDIA', 'vecino_run': '98765433',
             'vecino_nombre': 'Pedro Alvarado Soto', 'vecino_telefono': '912345678', 'vecino_email': '',
             'descripcion': 'Solicita orientación sobre el subsidio habitacional.'}
        d.update(extra)
        return d

    def registrar(self, usuario=None, **extra):
        self.client.force_login(usuario or self.administrativo)
        return self.client.post(reverse('atencion_add'), self.datos(**extra))


class RegistroAtencionTest(BaseAtencion):
    def test_registro_completo(self):
        r = self.registrar()
        a = Atencion.objects.get()
        self.assertRedirects(r, reverse('detalle_atencion', args=[a.id]))
        self.assertEqual(a.folio, f'AT-{self.hoy.year}-{a.id:06d}')
        self.assertEqual(a.vecino_run, '9.876.543-3')
        self.assertEqual(a.fecha_compromiso, self.hoy + timedelta(days=5))   # plazo del servicio
        self.assertEqual(a.registrado_por, self.administrativo)
        self.assertEqual(a.estado, 'INGRESADA')
        self.assertEqual(a.seguimientos.count(), 1)                          # historial inicial

    def test_validaciones(self):
        r = self.registrar(funcionario=self.func_rural.id, vecino_run='11', fecha=(self.hoy + timedelta(days=1)).isoformat(),
                           descripcion='corta', vecino_nombre='Ana2')
        self.assertContains(r, 'pertenece a Rural, no a Centro')
        self.assertContains(r, 'RUN inválido')
        self.assertContains(r, 'no puede ser futura')
        self.assertContains(r, 'al menos 15 caracteres')
        self.assertContains(r, 'nombre completo')
        self.assertFalse(Atencion.objects.exists())

    def test_no_duplica_solicitud_abierta(self):
        self.registrar()
        r = self.registrar()
        self.assertContains(r, 'ya tiene abierta la atención')
        self.assertEqual(Atencion.objects.count(), 1)

    def test_servicio_inactivo_no_se_ofrece(self):
        self.servicio.activo = False
        self.servicio.save()
        r = self.registrar()
        self.assertContains(r, 'Escoja una opción válida')


class SeguimientoTest(BaseAtencion):
    def setUp(self):
        self.registrar()
        self.a = Atencion.objects.get()

    def cambiar(self, usuario, estado, obs='Se contactó al vecino y se derivó el caso.'):
        self.client.force_login(usuario)
        return self.client.post(reverse('detalle_atencion', args=[self.a.id]), {'estado_nuevo': estado, 'observacion': obs})

    def test_supervisor_cambia_estado_con_historial(self):
        self.cambiar(self.supervisor, 'EN_PROCESO')
        self.cambiar(self.supervisor, 'RESUELTA')
        self.a.refresh_from_db()
        self.assertEqual(self.a.estado, 'RESUELTA')
        historial = list(self.a.seguimientos.values_list('estado_anterior', 'estado_nuevo'))
        self.assertEqual(historial, [('', 'INGRESADA'), ('INGRESADA', 'EN_PROCESO'), ('EN_PROCESO', 'RESUELTA')])
        self.assertEqual(Seguimiento.objects.last().usuario, self.supervisor)

    def test_transicion_invalida_y_observacion_corta(self):
        r = self.cambiar(self.supervisor, 'EN_PROCESO', obs='ok')
        self.assertContains(r, 'al menos 10 caracteres')
        self.cambiar(self.supervisor, 'RESUELTA')
        r = self.cambiar(self.supervisor, 'EN_PROCESO')    # cerrada: ya no admite cambios
        self.assertEqual(r.status_code, 403)

    def test_administrativo_no_cambia_estado(self):
        self.assertEqual(self.cambiar(self.administrativo, 'EN_PROCESO').status_code, 403)
        self.a.refresh_from_db()
        self.assertEqual(self.a.estado, 'INGRESADA')

    def test_solo_se_modifica_si_esta_ingresada(self):
        self.client.force_login(self.supervisor)
        self.assertEqual(self.client.get(reverse('modificar_atencion', args=[self.a.id])).status_code, 200)
        self.cambiar(self.supervisor, 'EN_PROCESO')
        r = self.client.get(reverse('modificar_atencion', args=[self.a.id]), follow=True)
        self.assertContains(r, 'Solo se pueden modificar')

    def test_solo_admin_elimina(self):
        self.client.force_login(self.supervisor)
        self.assertEqual(self.client.post(reverse('eliminar_atencion', args=[self.a.id])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse('eliminar_atencion', args=[self.a.id]))
        self.assertFalse(Atencion.objects.exists())
        self.assertFalse(Seguimiento.objects.exists())


class AlcanceTest(BaseAtencion):
    def test_administrativo_solo_ve_las_suyas(self):
        self.registrar(usuario=self.supervisor)
        ajena = Atencion.objects.get()
        self.client = self.client_class()  # sesión nueva (sin el mensaje de éxito del supervisor)
        self.client.force_login(self.administrativo)
        self.assertNotContains(self.client.get(reverse('atenciones')), ajena.folio)
        self.assertEqual(self.client.get(reverse('detalle_atencion', args=[ajena.id])).status_code, 404)
        self.client.force_login(self.supervisor)
        self.assertContains(self.client.get(reverse('atenciones')), ajena.folio)

    def test_busqueda_y_filtros(self):
        self.registrar()
        a = Atencion.objects.get()
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('atenciones'), {'q': 'alvarado'}), a.folio)
        self.assertContains(self.client.get(reverse('atenciones'), {'q': '9.876.543-3'}), a.folio)
        self.assertNotContains(self.client.get(reverse('atenciones'), {'estado': 'RESUELTA'}), a.folio)
        self.assertNotContains(self.client.get(reverse('atenciones'), {'delegacion': self.otra.id}), a.folio)

    def test_dashboard_muestra_indicadores(self):
        self.registrar()
        self.client.force_login(self.supervisor)
        r = self.client.get(reverse('dashboard'))
        self.assertEqual(r.context['resumen']['total'], 1)
        self.assertEqual(r.context['resumen']['ingresadas'], 1)
