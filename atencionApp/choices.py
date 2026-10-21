prioridades = (
    ('BAJA', 'Baja'),
    ('MEDIA', 'Media'),
    ('ALTA', 'Alta'),
)

estados = (
    ('INGRESADA', 'Ingresada'),
    ('EN_PROCESO', 'En proceso'),
    ('RESUELTA', 'Resuelta'),
    ('ANULADA', 'Anulada'),
)

# Cambios de estado permitidos (una atención resuelta o anulada queda cerrada)
transiciones = {
    'INGRESADA': ['EN_PROCESO', 'RESUELTA', 'ANULADA'],
    'EN_PROCESO': ['RESUELTA', 'ANULADA'],
    'RESUELTA': [],
    'ANULADA': [],
}
