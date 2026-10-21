"""
Carga datos de prueba (ficticios) y crea un usuario por perfil.

    python manage.py cargar_datos

La contraseña de los usuarios demo se toma de DEMO_PASSWORD (.env). Si no existe, se usa LaSerena2026.
"""
import os
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.utils import timezone

from atencionApp.models import Atencion, Seguimiento
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from usuarios.roles import ADMINISTRADOR, ADMINISTRATIVO, SUPERVISOR
from usuarios.servicios import sincronizar_roles

DELEGACIONES = [
    ('Centro', 'URBANO', 'Prat 451, La Serena'),
    ('Avenida del Mar', 'COSTERO', 'Av. del Mar 2100'),
    ('La Antena', 'URBANO', 'Los Copihues 120'),
    ('Las Compañías', 'URBANO', 'Av. Cuatro Esquinas 1500'),
    ('La Pampa', 'URBANO', 'Av. Los Perales 300'),
    ('Rural', 'RURAL', 'Algarrobito s/n'),
]
CARGOS = [
    ('Delegado Municipal', 'Dirige la delegación territorial.'),
    ('Gestor Social', 'Atiende solicitudes sociales de los vecinos.'),
    ('Territorial Org. Comunitarias', 'Coordina con juntas de vecinos y organizaciones.'),
    ('Apoyo Administrativo', 'Registro y tramitación de solicitudes.'),
]
SERVICIOS = [
    ('SOC-01', 'Orientación en subsidios', 'SOCIAL', 5),
    ('SOC-02', 'Entrega de ayuda social', 'SOCIAL', 10),
    ('TER-01', 'Reunión con junta de vecinos', 'TERRITORIAL', 15),
    ('INF-01', 'Reparación de alumbrado público', 'INFRAESTRUCTURA', 7),
    ('INF-02', 'Limpieza de microbasural', 'INFRAESTRUCTURA', 5),
    ('SEG-01', 'Solicitud de patrullaje preventivo', 'SEGURIDAD', 3),
    ('ADM-01', 'Certificado de residencia', 'ADMINISTRATIVO', 2),
]
# RUN ficticios con dígito verificador válido
FUNCIONARIOS = [
    ('11.111.111-1', 'Carolina', 'Rojas', 'Pizarro', 'F', 'Delegado Municipal', 'Centro'),
    ('12.345.678-5', 'Matías', 'Araya', 'Cortés', 'M', 'Gestor Social', 'Centro'),
    ('15.678.901-1', 'Fernanda', 'Tapia', 'Milla', 'F', 'Gestor Social', 'Las Compañías'),
    ('16.789.012-1', 'Javier', 'Contreras', 'Vega', 'M', 'Territorial Org. Comunitarias', 'Rural'),
    ('17.890.123-0', 'Valentina', 'Muñoz', 'Castillo', 'F', 'Apoyo Administrativo', 'La Pampa'),
    ('18.901.234-9', 'Diego', 'Olivares', 'Rivera', 'M', 'Territorial Org. Comunitarias', 'Avenida del Mar'),
]


class Command(BaseCommand):
    help = "Crea perfiles, usuarios demo y datos de ejemplo (ficticios)."

    def handle(self, *args, **options):
        sincronizar_roles()
        clave = os.getenv('DEMO_PASSWORD', 'LaSerena2026')

        usuarios = {}
        for username, nombre, apellido, rol in [
            ('admin', 'Ana', 'Administradora', ADMINISTRADOR),
            ('supervisor', 'Sergio', 'Supervisor', SUPERVISOR),
            ('administrativo', 'Andrea', 'Administrativa', ADMINISTRATIVO),
        ]:
            u, creado = User.objects.get_or_create(username=username, defaults={
                'first_name': nombre, 'last_name': apellido, 'email': f'{username}@sgr.local'})
            if creado:
                u.set_password(clave)
                u.save()
            u.groups.set([Group.objects.get(name=rol)])
            usuarios[rol] = u
        self.stdout.write(self.style.SUCCESS(
            "Usuarios demo: admin (Administrador), supervisor (Supervisor), administrativo (Administrativo)"))

        delegaciones = {n: Delegacion.objects.get_or_create(nombre=n, defaults={'sector': s, 'direccion': d})[0]
                        for n, s, d in DELEGACIONES}
        cargos = {n: Cargo.objects.get_or_create(nombre=n, defaults={'descripcion': d})[0] for n, d in CARGOS}
        servicios = {c: Servicio.objects.get_or_create(codigo=c, defaults={'nombre': n, 'tipo': t, 'plazo_dias': p})[0]
                     for c, n, t, p in SERVICIOS}
        funcionarios = []
        for run, nombre, paterno, materno, sexo, cargo, deleg in FUNCIONARIOS:
            f, _ = Funcionario.objects.get_or_create(run=run, defaults={
                'nombre': nombre, 'paterno': paterno, 'materno': materno, 'sexo': sexo,
                'cargo': cargos[cargo], 'delegacion': delegaciones[deleg],
                'email': f'{nombre.lower()}.{paterno.lower()}@laserena.cl'.replace('ñ', 'n').replace('á', 'a').replace('í', 'i').replace('é', 'e')})
            funcionarios.append(f)

        if not Atencion.objects.exists():
            hoy = timezone.localdate()
            ejemplos = [
                (funcionarios[1], 'SOC-01', '13.579.246-2', 'Rosa Elena Campos', 'Consulta por postulación a subsidio habitacional DS49.', 'ALTA', 12, 'EN_PROCESO'),
                (funcionarios[0], 'ADM-01', '9.876.543-3', 'Pedro Alvarado Soto', 'Solicita certificado de residencia para trámite escolar.', 'BAJA', 1, 'RESUELTA'),
                (funcionarios[2], 'SOC-02', '14.725.836-4', 'Marta Díaz Herrera', 'Familia afectada por incendio solicita ayuda social urgente.', 'ALTA', 3, 'INGRESADA'),
                (funcionarios[3], 'TER-01', '10.203.040-0', 'Junta de Vecinos Algarrobito', 'Solicitan reunión para coordinar operativo de limpieza del sector.', 'MEDIA', 20, 'INGRESADA'),
                (funcionarios[5], 'INF-01', '19.283.746-4', 'Luis Fuentes Paz', 'Luminaria apagada hace una semana frente a la plaza.', 'MEDIA', 2, 'EN_PROCESO'),
            ]
            for f, codigo, run, nombre, desc, prioridad, hace, estado in ejemplos:
                a = Atencion.objects.create(
                    fecha=hoy - timedelta(days=hace), delegacion=f.delegacion, servicio=servicios[codigo], funcionario=f,
                    vecino_run=run, vecino_nombre=nombre, descripcion=desc, prioridad=prioridad,
                    registrado_por=usuarios[ADMINISTRATIVO])
                Seguimiento.objects.create(atencion=a, estado_nuevo='INGRESADA', observacion='Atención registrada.',
                                           usuario=usuarios[ADMINISTRATIVO])
                if estado != 'INGRESADA':
                    Seguimiento.objects.create(atencion=a, estado_anterior='INGRESADA', estado_nuevo=estado,
                                               observacion='Seguimiento de ejemplo realizado por supervisión.',
                                               usuario=usuarios[SUPERVISOR])
                    a.estado = estado
                    a.save(update_fields=['estado'])
        self.stdout.write(self.style.SUCCESS("Delegaciones, cargos, servicios, funcionarios y atenciones de ejemplo listos."))
