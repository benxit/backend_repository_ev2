from usuarios.roles import rol_de, ADMINISTRADOR, SUPERVISOR, ADMINISTRATIVO


def perfil(request):
    """Deja disponible en TODOS los templates el perfil del usuario: {{ rol }}, {% if es_admin %}..."""
    rol = rol_de(request.user) if hasattr(request, 'user') else None
    # Filtros de la URL actual sin "page": la paginacion los conserva al cambiar de pagina
    parametros = request.GET.copy()
    parametros.pop('page', None)
    return {
        'parametros': parametros.urlencode(),
        'rol': rol,
        'es_admin': rol == ADMINISTRADOR,
        'es_supervisor': rol == SUPERVISOR,
        'es_administrativo': rol == ADMINISTRATIVO,
    }
