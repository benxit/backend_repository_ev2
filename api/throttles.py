from rest_framework.throttling import AnonRateThrottle


class TokenRateThrottle(AnonRateThrottle):
    """Límite propio (por defecto 10/min por IP) para obtener tokens: frena la fuerza bruta de contraseñas."""
    scope = 'token'
