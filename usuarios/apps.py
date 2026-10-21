from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _crear_roles(sender, **kwargs):
    from usuarios.servicios import sincronizar_roles
    sincronizar_roles()


class UsuariosConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'usuarios'

    def ready(self):
        # Despues de cada "migrate" se crean/actualizan los grupos y sus permisos (usuarios/roles.py)
        # (sin filtrar por app: asi corre tambien despues de crear los permisos de organizacionApp y atencionApp)
        post_migrate.connect(_crear_roles, dispatch_uid='sgr_crear_roles')
