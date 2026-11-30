"""Pruebas de la API RESTful: JWT, permisos por perfil, datos sensibles, CRUD, transacción, errores y Swagger."""
from datetime import timedelta
from unittest import mock

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from api.throttles import TokenRateThrottle
from api.views import AtencionViewSet
from atencionApp.models import Atencion, Seguimiento
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from usuarios.roles import ADMINISTRADOR, ADMINISTRATIVO, SUPERVISOR
from usuarios.servicios import sincronizar_roles

CLAVE = 'LaSerena2026'
RUN_VALIDO = '12.345.678-5'


class BaseApi(TestCase):
    @classmethod
    def setUpTestData(cls):
        sincronizar_roles()
        cls.admin = cls.crear('admin', ADMINISTRADOR)
        cls.supervisor = cls.crear('supervisor', SUPERVISOR)
        cls.administrativo = cls.crear('administrativo', ADMINISTRATIVO)
        cls.otro_administrativo = cls.crear('administrativo2', ADMINISTRATIVO)
        cls.centro = Delegacion.objects.create(nombre='Centro')
        cls.rural = Delegacion.objects.create(nombre='Rural', sector='RURAL')
        cls.cargo = Cargo.objects.create(nombre='Gestor Social')
        cls.servicio = Servicio.objects.create(codigo='SOC-01', nombre='Orientación en subsidios', plazo_dias=5)
        cls.servicio2 = Servicio.objects.create(codigo='ADM-01', nombre='Certificado de residencia', plazo_dias=2)
        cls.func = Funcionario.objects.create(run=RUN_VALIDO, nombre='Matías', paterno='Araya', materno='Cortés',
                                              email='matias@laserena.cl', telefono='+56 9 1111 2222',
                                              cargo=cls.cargo, delegacion=cls.centro)
        cls.func_rural = Funcionario.objects.create(run='11.111.111-1', nombre='Javier', paterno='Contreras',
                                                    cargo=cls.cargo, delegacion=cls.rural)

    @classmethod
    def crear(cls, username, rol):
        u = User.objects.create_user(username, f'{username}@test.cl', CLAVE)
        u.groups.add(Group.objects.get(name=rol))
        return u

    def setUp(self):
        cache.clear()   # los límites de peticiones (throttling) usan la caché
        self.client = APIClient()

    def como(self, usuario):
        """Autentica al cliente con un access token JWT del usuario."""
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(usuario).access_token}')
        return self.client

    def atencion(self, usuario=None, run='13.579.246-2', servicio=None, **extra):
        a = Atencion.objects.create(
            fecha=timezone.localdate(), delegacion=self.centro, servicio=servicio or self.servicio,
            funcionario=self.func, vecino_run=run, vecino_nombre='Rosa Elena Campos',
            vecino_telefono='+56 9 8765 4321', vecino_email='rosa@correo.cl',
            descripcion='Consulta por postulación a subsidio habitacional.',
            registrado_por=usuario or self.administrativo, **extra)
        Seguimiento.objects.create(atencion=a, estado_nuevo='INGRESADA', observacion='Atención registrada.',
                                   usuario=usuario or self.administrativo)
        return a

    def datos_atencion(self, **cambios):
        datos = {'fecha': str(timezone.localdate()), 'delegacion': self.centro.id, 'servicio': self.servicio.id,
                 'funcionario': self.func.id, 'prioridad': 'ALTA', 'vecino_run': '13.579.246-2',
                 'vecino_nombre': 'Rosa Elena Campos', 'vecino_telefono': '+56 9 8765 4321',
                 'vecino_email': 'rosa@correo.cl',
                 'descripcion': 'Consulta por postulación a subsidio habitacional.'}
        datos.update(cambios)
        return datos


# ======================================================================================= JWT
class JwtTest(BaseApi):
    def pedir_token(self, username='admin', password=CLAVE):
        return self.client.post('/api/token/', {'username': username, 'password': password}, format='json')

    def test_obtener_access_y_refresh(self):
        r = self.pedir_token()
        self.assertEqual(r.status_code, 200)
        self.assertEqual({'access', 'refresh', 'rol'}, set(r.json()))
        self.assertEqual(r.json()['rol'], ADMINISTRADOR)

    def test_credenciales_incorrectas_devuelven_401_json_sin_revelar_cual_fallo(self):
        r1 = self.pedir_token(password='incorrecta1')
        r2 = self.pedir_token(username='noexiste')
        for r in (r1, r2):
            self.assertEqual(r.status_code, 401)
            self.assertEqual(r.json()['codigo'], 401)
            self.assertIn('mensaje', r.json())
        self.assertEqual(r1.json()['mensaje'], r2.json()['mensaje'])

    def test_usuario_sin_perfil_no_obtiene_token(self):
        User.objects.create_user('sinperfil', 'x@test.cl', CLAVE)
        r = self.pedir_token('sinperfil')
        self.assertEqual(r.status_code, 401)
        self.assertNotIn('access', r.json())

    def test_usuario_inactivo_no_obtiene_token(self):
        User.objects.filter(username='admin').update(is_active=False)
        self.assertEqual(self.pedir_token().status_code, 401)

    def test_token_no_contiene_datos_personales(self):
        from rest_framework_simplejwt.tokens import AccessToken
        claims = AccessToken(self.pedir_token().json()['access']).payload
        self.assertEqual(claims['rol'], ADMINISTRADOR)
        self.assertEqual(claims['username'], 'admin')
        self.assertNotIn('email', claims)
        self.assertNotIn('password', claims)

    def test_access_token_abre_endpoint_protegido(self):
        token = self.pedir_token('supervisor').json()['access']
        r = self.client.get('/api/perfil/', HTTP_AUTHORIZATION=f'Bearer {token}')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['rol'], SUPERVISOR)

    def test_renovar_entrega_nuevo_access_y_rota_el_refresh(self):
        refresh = self.pedir_token().json()['refresh']
        r = self.client.post('/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())
        self.assertNotEqual(r.json()['refresh'], refresh)
        # el refresh anterior quedó en la lista negra: no se puede reutilizar
        self.assertEqual(self.client.post('/api/token/refresh/', {'refresh': refresh}, format='json').status_code, 401)

    def test_revocar_refresh_impide_renovar(self):
        refresh = self.pedir_token().json()['refresh']
        self.assertEqual(self.client.post('/api/token/revoke/', {'refresh': refresh}, format='json').status_code, 200)
        self.assertEqual(self.client.post('/api/token/refresh/', {'refresh': refresh}, format='json').status_code, 401)

    def test_verificar_token(self):
        tokens = self.pedir_token().json()
        self.assertEqual(self.client.post('/api/token/verify/', {'token': tokens['access']}, format='json').status_code, 200)
        self.assertEqual(self.client.post('/api/token/verify/', {'token': 'basura'}, format='json').status_code, 401)

    def test_refresh_token_no_sirve_como_access(self):
        refresh = self.pedir_token().json()['refresh']
        r = self.client.get('/api/perfil/', HTTP_AUTHORIZATION=f'Bearer {refresh}')
        self.assertEqual(r.status_code, 401)

    def test_limite_de_intentos_en_el_login(self):
        with mock.patch.object(TokenRateThrottle, 'THROTTLE_RATES', {'token': '3/min'}):
            codigos = [self.pedir_token(password='mala-clave-1').status_code for _ in range(5)]
        self.assertEqual(codigos[:3], [401, 401, 401])
        self.assertEqual(codigos[3:], [429, 429])


    def test_renovar_o_verificar_no_gasta_los_intentos_de_login(self):
        with mock.patch.object(TokenRateThrottle, 'THROTTLE_RATES', {'token': '3/min'}):
            for _ in range(5):
                self.client.post('/api/token/verify/', {'token': 'basura'}, format='json')
                self.client.post('/api/token/refresh/', {'refresh': 'basura'}, format='json')
            self.assertEqual(self.pedir_token().status_code, 200)

    def test_swagger_no_publica_la_clave_demo(self):
        self.assertNotIn(CLAVE, self.client.get('/api/schema/').content.decode())


class ProteccionDeEndpointsTest(BaseApi):
    RUTAS = ['/api/perfil/', '/api/delegaciones/', '/api/cargos/', '/api/servicios/', '/api/funcionarios/',
             '/api/atenciones/', '/api/atenciones/1/seguimientos/']

    def test_sin_token_todo_devuelve_401_json(self):
        for ruta in self.RUTAS:
            r = self.client.get(ruta)
            self.assertEqual(r.status_code, 401, ruta)
            self.assertEqual(r['Content-Type'], 'application/json', ruta)
            self.assertEqual(r.json()['codigo'], 401, ruta)

    def test_token_invalido_devuelve_401(self):
        r = self.client.get('/api/funcionarios/', HTTP_AUTHORIZATION='Bearer esto.no.es.un.jwt')
        self.assertEqual(r.status_code, 401)

    def test_escrituras_sin_token_devuelven_401(self):
        self.assertEqual(self.client.post('/api/cargos/', {'nombre': 'Nuevo'}, format='json').status_code, 401)
        self.assertEqual(self.client.delete(f'/api/cargos/{self.cargo.id}/').status_code, 401)

    def test_usuario_sin_perfil_recibe_403_aunque_tenga_token(self):
        u = User.objects.create_user('sinperfil', 'x@test.cl', CLAVE)
        r = self.como(u).get('/api/servicios/')
        self.assertEqual(r.status_code, 403)

    def test_indice_y_documentacion_son_publicos(self):
        self.assertEqual(self.client.get('/api/').status_code, 200)
        self.assertEqual(self.client.get('/api/swagger/').status_code, 200)
        self.assertEqual(self.client.get('/api/schema/').status_code, 200)


# ======================================================================================= Permisos
class PermisosPorPerfilTest(BaseApi):
    def test_administrativo_no_accede_a_delegaciones_ni_cargos(self):
        c = self.como(self.administrativo)
        self.assertEqual(c.get('/api/delegaciones/').status_code, 403)
        self.assertEqual(c.get('/api/cargos/').status_code, 403)

    def test_administrativo_solo_lee_servicios_y_funcionarios(self):
        c = self.como(self.administrativo)
        self.assertEqual(c.get('/api/servicios/').status_code, 200)
        self.assertEqual(c.get('/api/funcionarios/').status_code, 200)
        self.assertEqual(c.post('/api/servicios/', {'codigo': 'SOC-77', 'nombre': 'X servicio'}, format='json').status_code, 403)
        self.assertEqual(c.delete(f'/api/funcionarios/{self.func.id}/').status_code, 403)

    def test_supervisor_ve_delegaciones_pero_no_las_modifica(self):
        c = self.como(self.supervisor)
        self.assertEqual(c.get('/api/delegaciones/').status_code, 200)
        self.assertEqual(c.post('/api/delegaciones/', {'nombre': 'Nueva'}, format='json').status_code, 403)
        self.assertEqual(c.delete(f'/api/delegaciones/{self.rural.id}/').status_code, 403)

    def test_supervisor_crea_y_modifica_funcionarios_pero_no_elimina(self):
        c = self.como(self.supervisor)
        self.assertEqual(c.patch(f'/api/funcionarios/{self.func.id}/', {'activo': False}, format='json').status_code, 200)
        self.assertEqual(c.delete(f'/api/funcionarios/{self.func.id}/').status_code, 403)

    def test_403_tiene_formato_json_uniforme(self):
        r = self.como(self.administrativo).get('/api/cargos/')
        self.assertEqual(r.json()['codigo'], 403)
        self.assertEqual(r.json()['error'], 'Forbidden')
        self.assertTrue(r.json()['mensaje'])


# ======================================================================================= Datos sensibles
class DatosSensiblesTest(BaseApi):
    SENSIBLES_FUNC = {'run', 'sexo', 'email', 'telefono', 'fecha_ingreso', 'creado'}
    SENSIBLES_ATENCION = {'vecino_run', 'vecino_telefono', 'vecino_email'}

    def test_administrador_ve_todos_los_campos_del_funcionario(self):
        r = self.como(self.admin).get(f'/api/funcionarios/{self.func.id}/')
        self.assertTrue(self.SENSIBLES_FUNC <= set(r.json()))
        self.assertEqual(r.json()['email'], 'matias@laserena.cl')

    def test_perfiles_restringidos_no_ven_campos_sensibles_del_funcionario(self):
        for usuario in (self.supervisor, self.administrativo):
            c = self.como(usuario)
            detalle = c.get(f'/api/funcionarios/{self.func.id}/').json()
            lista = c.get('/api/funcionarios/').json()['results'][0]
            for datos in (detalle, lista):
                self.assertFalse(self.SENSIBLES_FUNC & set(datos), usuario.username)
                self.assertIn('nombre_completo', datos)
            self.assertNotIn('matias@laserena.cl', str(c.get('/api/funcionarios/').content))

    def test_respuesta_de_escritura_tambien_oculta_sensibles(self):
        c = self.como(self.supervisor)
        r = c.post('/api/funcionarios/', {'run': '15.678.901-1', 'nombre': 'Fernanda', 'paterno': 'Tapia',
                                          'email': 'f.tapia@laserena.cl', 'telefono': '+56 9 5555 6666',
                                          'cargo': self.cargo.id, 'delegacion': self.centro.id}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertFalse(self.SENSIBLES_FUNC & set(r.json()))
        self.assertTrue(Funcionario.objects.filter(run='15.678.901-1', email='f.tapia@laserena.cl').exists())

    def test_no_se_puede_buscar_ni_ordenar_por_campos_sensibles(self):
        c = self.como(self.supervisor)
        self.assertEqual(c.get('/api/funcionarios/?search=matias@laserena').json()['count'], 0)
        self.assertEqual(c.get('/api/funcionarios/?search=12.345.678').json()['count'], 0)
        self.assertEqual(c.get('/api/funcionarios/?search=Araya').json()['count'], 1)
        # ordenar por un campo no permitido se ignora (no genera error ni filtra datos)
        self.assertEqual(c.get('/api/funcionarios/?ordering=email').status_code, 200)

    def test_atencion_oculta_datos_de_contacto_del_vecino(self):
        a = self.atencion()
        admin = self.como(self.admin).get(f'/api/atenciones/{a.id}/').json()
        self.assertTrue(self.SENSIBLES_ATENCION <= set(admin))
        for usuario in (self.supervisor, self.administrativo):
            datos = self.como(usuario).get('/api/atenciones/').json()['results']
            if usuario == self.administrativo:
                datos = self.como(usuario).get('/api/atenciones/').json()['results']
            for fila in datos:
                self.assertFalse(self.SENSIBLES_ATENCION & set(fila))
        self.assertNotIn('rosa@correo.cl', str(self.como(self.supervisor).get(f'/api/atenciones/{a.id}/').content))

    def test_buscar_por_run_del_vecino_solo_funciona_para_el_administrador(self):
        self.atencion()
        self.assertEqual(self.como(self.admin).get('/api/atenciones/?q=13.579').json()['count'], 1)
        self.assertEqual(self.como(self.supervisor).get('/api/atenciones/?q=13.579').json()['count'], 0)

    def test_ninguna_respuesta_expone_contrasenas(self):
        for ruta in ['/api/perfil/', '/api/funcionarios/', '/api/atenciones/']:
            self.assertNotIn('password', str(self.como(self.admin).get(ruta).content).lower())


# ======================================================================================= CRUD mantenedores
class CrudMantenedoresTest(BaseApi):
    def test_funcionario_crud_completo_como_administrador(self):
        c = self.como(self.admin)
        nuevo = {'run': '15.678.901-1', 'nombre': 'Fernanda', 'paterno': 'Tapia', 'email': 'f@laserena.cl',
                 'cargo': self.cargo.id, 'delegacion': self.centro.id}
        r = c.post('/api/funcionarios/', nuevo, format='json')
        self.assertEqual(r.status_code, 201)
        fid = r.json()['id']
        self.assertEqual(c.get(f'/api/funcionarios/{fid}/').status_code, 200)
        nuevo['nombre'] = 'Fernanda Paz'
        self.assertEqual(c.put(f'/api/funcionarios/{fid}/', nuevo, format='json').json()['nombre'], 'Fernanda Paz')
        self.assertEqual(c.patch(f'/api/funcionarios/{fid}/', {'activo': False}, format='json').json()['activo'], False)
        r = c.delete(f'/api/funcionarios/{fid}/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('eliminado correctamente', r.json()['mensaje'])
        self.assertEqual(c.get(f'/api/funcionarios/{fid}/').status_code, 404)

    def test_run_se_normaliza_y_se_valida(self):
        c = self.como(self.admin)
        base = {'nombre': 'Ana', 'paterno': 'Lopez', 'cargo': self.cargo.id, 'delegacion': self.centro.id}
        r = c.post('/api/funcionarios/', {**base, 'run': '156789011'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['run'], '15.678.901-1')
        r = c.post('/api/funcionarios/', {**base, 'run': '12.345.678-9'}, format='json')   # dígito verificador malo
        self.assertEqual(r.status_code, 400)
        self.assertIn('run', r.json()['detalle'])
        r = c.post('/api/funcionarios/', {**base, 'run': '12345678-5'}, format='json')     # ya existe (otro formato)
        self.assertEqual(r.status_code, 400)

    def test_error_400_tiene_formato_descriptivo(self):
        r = self.como(self.admin).post('/api/cargos/', {}, format='json')
        self.assertEqual(r.status_code, 400)
        cuerpo = r.json()
        self.assertEqual((cuerpo['codigo'], cuerpo['error']), (400, 'Bad Request'))
        self.assertEqual(cuerpo['mensaje'], 'Los datos enviados no son válidos.')
        self.assertIn('nombre', cuerpo['detalle'])

    def test_validaciones_de_servicio_y_delegacion(self):
        c = self.como(self.admin)
        self.assertEqual(c.post('/api/servicios/', {'codigo': 'mal', 'nombre': 'Servicio X'}, format='json').status_code, 400)
        self.assertEqual(c.post('/api/servicios/', {'codigo': 'soc-09', 'nombre': 'Servicio X', 'plazo_dias': 200}, format='json').status_code, 400)
        r = c.post('/api/servicios/', {'codigo': 'soc-09', 'nombre': 'Servicio X', 'plazo_dias': 7}, format='json')
        self.assertEqual((r.status_code, r.json()['codigo']), (201, 'SOC-09'))
        self.assertEqual(c.post('/api/delegaciones/', {'nombre': 'centro'}, format='json').status_code, 400)  # duplicada
        self.assertEqual(c.post('/api/delegaciones/', {'nombre': 'Nueva', 'telefono': 'abc'}, format='json').status_code, 400)

    def test_eliminar_con_dependientes_devuelve_409(self):
        r = self.como(self.admin).delete(f'/api/cargos/{self.cargo.id}/')
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()['error'], 'Conflict')
        self.assertTrue(Cargo.objects.filter(pk=self.cargo.pk).exists())

    def test_recurso_inexistente_devuelve_404_json(self):
        r = self.como(self.admin).get('/api/funcionarios/99999/')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()['codigo'], 404)
        self.assertEqual(r.json()['mensaje'], 'No se encontró el registro solicitado.')

    def test_ruta_inexistente_de_la_api_devuelve_404_json(self):
        r = self.como(self.admin).get('/api/no-existe/')
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r['Content-Type'], 'application/json')

    def test_metodo_no_permitido_devuelve_405_json(self):
        r = self.como(self.admin).put('/api/perfil/', {}, format='json')
        self.assertEqual(r.status_code, 405)
        self.assertEqual(r.json()['codigo'], 405)

    def test_json_mal_formado_devuelve_400(self):
        r = self.como(self.admin).post('/api/cargos/', '{no es json', content_type='application/json')
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()['codigo'], 400)

    def test_paginacion_busqueda_y_orden(self):
        for i in range(12):
            Cargo.objects.create(nombre=f'Cargo de prueba {i:02d}')
        c = self.como(self.admin)
        pagina = c.get('/api/cargos/').json()
        self.assertEqual((pagina['count'], len(pagina['results'])), (13, 10))
        self.assertEqual(c.get('/api/cargos/?search=prueba 07').json()['count'], 1)
        nombres = [x['nombre'] for x in c.get('/api/cargos/?ordering=-nombre').json()['results']]
        self.assertEqual(nombres, sorted(nombres, reverse=True))

    def test_error_inesperado_devuelve_500_json_sin_filtrar_detalles(self):
        with mock.patch.object(AtencionViewSet, 'list', side_effect=Exception('clave-secreta-interna')), \
                self.assertLogs('api', level='ERROR'):   # el error queda en el log del servidor
            r = self.como(self.admin).get('/api/atenciones/')
        self.assertEqual(r.status_code, 500)
        self.assertEqual(r.json()['codigo'], 500)
        self.assertNotIn('clave-secreta-interna', r.content.decode())


# ======================================================================================= Transacción
class TransaccionAtencionTest(BaseApi):
    def test_registrar_atencion_genera_folio_fecha_compromiso_y_primer_seguimiento(self):
        r = self.como(self.administrativo).post('/api/atenciones/', self.datos_atencion(), format='json')
        self.assertEqual(r.status_code, 201, r.content)
        datos = r.json()
        self.assertTrue(datos['folio'].startswith(f'AT-{timezone.localdate().year}-'))
        self.assertEqual(datos['estado'], 'INGRESADA')
        self.assertEqual(datos['fecha_compromiso'], str(timezone.localdate() + timedelta(days=5)))
        self.assertEqual(datos['registrado_por'], 'administrativo')
        a = Atencion.objects.get(pk=datos['id'])
        self.assertEqual(a.seguimientos.count(), 1)
        self.assertEqual(a.registrado_por, self.administrativo)

    def test_estado_y_folio_no_se_pueden_forzar_al_crear(self):
        r = self.como(self.admin).post('/api/atenciones/', self.datos_atencion(estado='RESUELTA', folio='X-1'), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()['estado'], 'INGRESADA')
        self.assertNotEqual(r.json()['folio'], 'X-1')

    def test_reglas_de_negocio(self):
        c = self.como(self.admin)
        r = c.post('/api/atenciones/', self.datos_atencion(funcionario=self.func_rural.id), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('funcionario', r.json()['detalle'])
        r = c.post('/api/atenciones/', self.datos_atencion(fecha=str(timezone.localdate() + timedelta(days=1))), format='json')
        self.assertIn('fecha', r.json()['detalle'])
        r = c.post('/api/atenciones/', self.datos_atencion(fecha=str(timezone.localdate() - timedelta(days=40))), format='json')
        self.assertIn('fecha', r.json()['detalle'])
        r = c.post('/api/atenciones/', self.datos_atencion(vecino_run='12.345.678-9'), format='json')
        self.assertIn('vecino_run', r.json()['detalle'])
        r = c.post('/api/atenciones/', self.datos_atencion(vecino_nombre='Rosa 123'), format='json')
        self.assertIn('vecino_nombre', r.json()['detalle'])
        r = c.post('/api/atenciones/', self.datos_atencion(descripcion='corta'), format='json')
        self.assertIn('descripcion', r.json()['detalle'])
        self.assertEqual(Atencion.objects.count(), 0)

    def test_no_se_permiten_dos_solicitudes_abiertas_del_mismo_servicio(self):
        self.atencion()
        r = self.como(self.admin).post('/api/atenciones/', self.datos_atencion(), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('servicio', r.json()['detalle'])

    def test_registro_inactivo_no_se_puede_usar(self):
        Servicio.objects.filter(pk=self.servicio.pk).update(activo=False)
        r = self.como(self.admin).post('/api/atenciones/', self.datos_atencion(), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('servicio', r.json()['detalle'])

    def test_administrativo_solo_ve_sus_atenciones(self):
        propia = self.atencion(self.administrativo)
        ajena = self.atencion(self.otro_administrativo, run='9.876.543-3', servicio=self.servicio2)
        c = self.como(self.administrativo)
        self.assertEqual([x['id'] for x in c.get('/api/atenciones/').json()['results']], [propia.id])
        self.assertEqual(c.get(f'/api/atenciones/{ajena.id}/').status_code, 404)
        self.assertEqual(c.get(f'/api/atenciones/{ajena.id}/seguimientos/').status_code, 404)
        self.assertEqual(self.como(self.supervisor).get('/api/atenciones/').json()['count'], 2)

    def test_filtros_de_consulta(self):
        self.atencion()
        self.atencion(run='9.876.543-3', servicio=self.servicio2, estado='RESUELTA')
        c = self.como(self.admin)
        self.assertEqual(c.get('/api/atenciones/?estado=RESUELTA').json()['count'], 1)
        self.assertEqual(c.get(f'/api/atenciones/?servicio={self.servicio.id}').json()['count'], 1)
        self.assertEqual(c.get('/api/atenciones/?q=Rosa').json()['count'], 2)
        self.assertEqual(c.get('/api/atenciones/?desde=2999-01-01').json()['count'], 0)
        r = c.get('/api/atenciones/?desde=no-es-fecha')
        self.assertEqual(r.status_code, 400)
        self.assertIn('desde', r.json()['detalle'])

    def test_modificar_solo_en_estado_ingresada(self):
        a = self.atencion()
        c = self.como(self.admin)
        r = c.patch(f'/api/atenciones/{a.id}/', {'prioridad': 'BAJA'}, format='json')
        self.assertEqual((r.status_code, r.json()['prioridad']), (200, 'BAJA'))
        Atencion.objects.filter(pk=a.pk).update(estado='EN_PROCESO')
        r = c.patch(f'/api/atenciones/{a.id}/', {'prioridad': 'ALTA'}, format='json')
        self.assertEqual(r.status_code, 409)

    def test_put_completo(self):
        a = self.atencion()
        r = self.como(self.admin).put(f'/api/atenciones/{a.id}/', self.datos_atencion(prioridad='BAJA'), format='json')
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()['prioridad'], 'BAJA')

    def test_cambiar_estado_deja_historial(self):
        a = self.atencion()
        c = self.como(self.supervisor)
        r = c.post(f'/api/atenciones/{a.id}/cambiar-estado/',
                   {'estado_nuevo': 'EN_PROCESO', 'observacion': 'Se contactó al vecino.'}, format='json')
        self.assertEqual((r.status_code, r.json()['estado']), (200, 'EN_PROCESO'))
        historial = c.get(f'/api/atenciones/{a.id}/seguimientos/').json()
        self.assertEqual([s['estado_nuevo'] for s in historial], ['INGRESADA', 'EN_PROCESO'])
        self.assertEqual(historial[-1]['usuario'], 'supervisor')
        self.assertEqual(historial[-1]['estado_anterior'], 'INGRESADA')

    def test_cambiar_estado_valida_transiciones_y_observacion(self):
        a = self.atencion()
        c = self.como(self.admin)
        url = f'/api/atenciones/{a.id}/cambiar-estado/'
        self.assertEqual(c.post(url, {'estado_nuevo': 'EN_PROCESO', 'observacion': 'corta'}, format='json').status_code, 400)
        self.assertEqual(c.post(url, {'estado_nuevo': 'INVENTADO', 'observacion': 'Observación válida.'}, format='json').status_code, 400)
        self.assertEqual(c.post(url, {'estado_nuevo': 'RESUELTA', 'observacion': 'Se resolvió el caso.'}, format='json').status_code, 200)
        # una atención resuelta queda cerrada
        r = c.post(url, {'estado_nuevo': 'EN_PROCESO', 'observacion': 'Intento reabrir.'}, format='json')
        self.assertEqual(r.status_code, 409)
        self.assertEqual(Seguimiento.objects.filter(atencion=a).count(), 2)

    def test_administrativo_no_puede_cambiar_estado(self):
        a = self.atencion(self.administrativo)
        r = self.como(self.administrativo).post(f'/api/atenciones/{a.id}/cambiar-estado/',
                                                {'estado_nuevo': 'EN_PROCESO', 'observacion': 'Observación válida.'}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_solo_administrador_elimina_atenciones(self):
        a = self.atencion()
        self.assertEqual(self.como(self.supervisor).delete(f'/api/atenciones/{a.id}/').status_code, 403)
        self.assertEqual(self.como(self.administrativo).delete(f'/api/atenciones/{a.id}/').status_code, 403)
        r = self.como(self.admin).delete(f'/api/atenciones/{a.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Atencion.objects.filter(pk=a.pk).exists())
        self.assertEqual(Seguimiento.objects.filter(atencion_id=a.pk).count(), 0)


# ======================================================================================= Swagger
class SwaggerTest(BaseApi):
    def test_swagger_ui_y_redoc(self):
        self.assertContains(self.client.get('/api/swagger/'), 'swagger-ui')
        self.assertEqual(self.client.get('/api/redoc/').status_code, 200)

    def test_esquema_openapi_declara_jwt_y_todos_los_recursos(self):
        import yaml
        esquema = yaml.safe_load(self.client.get('/api/schema/').content)
        self.assertEqual(esquema['components']['securitySchemes']['jwtAuth']['scheme'], 'bearer')
        for ruta in ['/api/token/', '/api/token/refresh/', '/api/perfil/', '/api/delegaciones/', '/api/cargos/',
                     '/api/servicios/', '/api/funcionarios/', '/api/funcionarios/{id}/', '/api/atenciones/',
                     '/api/atenciones/{id}/cambiar-estado/', '/api/atenciones/{id}/seguimientos/']:
            self.assertIn(ruta, esquema['paths'], ruta)
        self.assertEqual(set(esquema['paths']['/api/funcionarios/{id}/']) - {'parameters'},
                         {'get', 'put', 'patch', 'delete'})
        # el login no exige token; los demás endpoints sí
        self.assertNotIn('security', esquema['paths']['/api/token/']['post'])
        self.assertEqual(esquema['paths']['/api/cargos/']['get']['security'], [{'jwtAuth': []}])


class AplicacionWebIntactaTest(BaseApi):
    """La API no debe alterar la aplicación web de la Evaluación 3."""

    def test_login_web_y_dashboard_siguen_funcionando(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get('/dashboard/').status_code, 200)

    def test_404_de_la_web_sigue_siendo_html(self):
        r = self.client.get('/ruta-que-no-existe/')
        self.assertEqual(r.status_code, 404)
        self.assertIn('text/html', r['Content-Type'])
