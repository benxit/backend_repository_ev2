"""
Control de acceso de la API (criterio: "Restricción de permisos").

Se reutilizan los perfiles de la Evaluación 3 (grupos Administrador / Supervisor / Administrativo) y sus
permisos nativos de Django view/add/change/delete: la API y la aplicación web aplican las mismas reglas.
"""
from rest_framework.permissions import BasePermission, DjangoModelPermissions

from usuarios.roles import ADMINISTRADOR, rol_de


def es_administrador(user):
    return rol_de(user) == ADMINISTRADOR


class TienePerfil(BasePermission):
    """Un usuario sin perfil asignado no puede consumir la API aunque tenga un token."""
    message = 'Tu usuario no tiene un perfil asignado. Solicita acceso al Administrador.'

    def has_permission(self, request, view):
        return rol_de(request.user) is not None


class PermisosDeModelo(DjangoModelPermissions):
    """
    Igual que DjangoModelPermissions pero también exige el permiso `view` para consultar (GET),
    y no solo para escribir. GET->view, POST->add, PUT/PATCH->change, DELETE->delete.
    """
    perms_map = {
        'GET': ['%(app_label)s.view_%(model_name)s'],
        'OPTIONS': [],
        'HEAD': ['%(app_label)s.view_%(model_name)s'],
        'POST': ['%(app_label)s.add_%(model_name)s'],
        'PUT': ['%(app_label)s.change_%(model_name)s'],
        'PATCH': ['%(app_label)s.change_%(model_name)s'],
        'DELETE': ['%(app_label)s.delete_%(model_name)s'],
    }


class PuedeCambiarEstado(BasePermission):
    message = 'Tu perfil no puede cambiar el estado de las atenciones.'

    def has_permission(self, request, view):
        return request.user.has_perm('atencionApp.cambiar_estado_atencion')
