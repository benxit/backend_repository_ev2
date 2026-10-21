"""Validación del RUN chileno (módulo 11), reutilizada por funcionarios y vecinos."""
import re
from django.core.exceptions import ValidationError


def limpiar_run(valor):
    return re.sub(r'[^0-9kK]', '', str(valor or '')).upper()


def digito_verificador(cuerpo):
    suma, factor = 0, 2
    for d in reversed(cuerpo):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    return '0' if resto == 11 else 'K' if resto == 10 else str(resto)


def validar_run(valor):
    limpio = limpiar_run(valor)
    if len(limpio) < 8 or len(limpio) > 9 or not limpio[:-1].isdigit():
        raise ValidationError('RUN inválido. Formato esperado: 12.345.678-5')
    if digito_verificador(limpio[:-1]) != limpio[-1]:
        raise ValidationError('RUN inválido: el dígito verificador no corresponde.')


def formatear_run(valor):
    limpio = limpiar_run(valor)
    if len(limpio) < 2 or not limpio[:-1].isdigit():
        return str(valor or '').strip()
    return f"{int(limpio[:-1]):,}".replace(',', '.') + f"-{limpio[-1]}"
