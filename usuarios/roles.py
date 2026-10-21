"""
Perfiles del sistema y permisos de cada uno (Requerimientos de Autenticación de la evaluación).

Se usan los GRUPOS y PERMISOS nativos de Django: cada grupo recibe permisos del tipo
"app.accion_modelo" (view / add / change / delete) y las vistas los exigen con @permission_required.
El comando `python manage.py crear_roles` crea/actualiza los grupos con esta tabla.
"""

ADMINISTRADOR = 'Administrador'
SUPERVISOR = 'Supervisor'
ADMINISTRATIVO = 'Administrativo'
ROLES = [ADMINISTRADOR, SUPERVISOR, ADMINISTRATIVO]

# Modelos del sistema: (app, modelo)
MODELOS = {
    'delegacion': 'organizacionApp',
    'cargo': 'organizacionApp',
    'servicio': 'organizacionApp',
    'funcionario': 'organizacionApp',
    'atencion': 'atencionApp',
    'seguimiento': 'atencionApp',
}
TODAS = ['view', 'add', 'change', 'delete']

PERMISOS = {
    # Acceso total: todos los mantenedores, todas las transacciones y gestión de usuarios.
    ADMINISTRADOR: {
        **{modelo: TODAS for modelo in MODELOS},
        'user': TODAS,
        'group': ['view'],
        'extra': ['atencionApp.cambiar_estado_atencion', 'atencionApp.ver_todas_atencion'],
    },
    # Permisos intermedios: gestiona funcionarios y servicios (sin eliminar), ve delegaciones y cargos,
    # y supervisa todas las atenciones (cambia su estado). No administra usuarios ni elimina registros.
    SUPERVISOR: {
        'delegacion': ['view'],
        'cargo': ['view'],
        'servicio': ['view', 'add', 'change'],
        'funcionario': ['view', 'add', 'change'],
        'atencion': ['view', 'add', 'change'],
        'seguimiento': ['view', 'add'],
        'extra': ['atencionApp.cambiar_estado_atencion', 'atencionApp.ver_todas_atencion'],
    },
    # Permisos mínimos: registra atenciones y consulta las suyas. Solo lectura de funcionarios y servicios.
    ADMINISTRATIVO: {
        'servicio': ['view'],
        'funcionario': ['view'],
        'atencion': ['view', 'add'],
        'seguimiento': ['view'],
    },
}


def rol_de(user):
    """Nombre del perfil del usuario (el superusuario se considera Administrador)."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMINISTRADOR
    nombres = set(user.groups.values_list('name', flat=True))
    for rol in ROLES:  # si tuviera varios, gana el de mayor nivel
        if rol in nombres:
            return rol
    return None
