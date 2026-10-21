from django.contrib.auth.models import Group, Permission

from usuarios.roles import MODELOS, PERMISOS


def sincronizar_roles():
    """Crea los grupos y les asigna exactamente los permisos definidos en roles.PERMISOS."""
    for rol, tabla in PERMISOS.items():
        grupo, _ = Group.objects.get_or_create(name=rol)
        permisos = []
        for modelo, acciones in tabla.items():
            if modelo == 'extra':
                for completo in acciones:
                    app, codename = completo.split('.')
                    permisos += list(Permission.objects.filter(content_type__app_label=app, codename=codename))
                continue
            app = MODELOS.get(modelo, 'auth')
            codenames = [f'{accion}_{modelo}' for accion in acciones]
            permisos += list(Permission.objects.filter(content_type__app_label=app, codename__in=codenames))
        grupo.permissions.set(permisos)
