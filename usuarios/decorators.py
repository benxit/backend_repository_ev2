from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from usuarios.roles import rol_de


def role_required(*roles):
    """
    Restringe una vista a uno o más perfiles. Ejemplo:

        @role_required('Administrador')
        def listar_usuarios(request): ...

    Si no hay sesión, redirige al login. Si el perfil no corresponde, responde 403 (templates/403.html).
    """
    def decorador(vista):
        @login_required
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if rol_de(request.user) not in roles:
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador
