from django.core.management.base import BaseCommand

from usuarios.servicios import sincronizar_roles


class Command(BaseCommand):
    help = "Crea o actualiza los perfiles (grupos) y sus permisos segun usuarios/roles.py"

    def handle(self, *args, **options):
        sincronizar_roles()
        self.stdout.write(self.style.SUCCESS("Perfiles Administrador, Supervisor y Administrativo actualizados."))
