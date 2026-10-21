from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.models import Group, User
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from atencionApp.models import Atencion
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio
from usuarios.decorators import role_required
from usuarios.forms import CambiarPasswordForm, LoginForm, UsuarioForm
from usuarios.roles import ADMINISTRADOR, ADMINISTRATIVO, ROLES, SUPERVISOR, rol_de


# ---------------------------------------------------------------- Inicio y cierre de sesión

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            usuario = form.get_user()
            if rol_de(usuario) is None:
                messages.error(request, "Tu usuario no tiene un perfil asignado. Contacta al administrador.")
            else:
                login(request, usuario)
                messages.success(request, f"Bienvenido/a, {usuario.get_full_name() or usuario.username}.")
                destino = request.GET.get('next')
                # Solo se permite volver a una página interna (evita redirecciones abiertas)
                if destino and destino.startswith('/') and not destino.startswith('//'):
                    return redirect(destino)
                return redirect('dashboard')
    else:
        form = LoginForm(request)
    return render(request, 'usuarios/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "Cerraste sesión correctamente.")
    return redirect('login')


@login_required
def cambiar_password(request):
    if request.method == 'POST':
        form = CambiarPasswordForm(request.user, request.POST)
        if form.is_valid():
            usuario = form.save()
            update_session_auth_hash(request, usuario)  # no cerrar la sesión actual
            messages.success(request, "Tu contraseña fue actualizada.")
            return redirect('dashboard')
    else:
        form = CambiarPasswordForm(request.user)
    return render(request, 'usuarios/cambiar_password.html', {'form': form})


# ---------------------------------------------------------------- Dashboards por perfil

def _resumen_atenciones(qs):
    hoy = timezone.localdate()
    por_estado = dict(qs.values_list('estado').annotate(n=Count('id')))
    return {
        'total': qs.count(),
        'ingresadas': por_estado.get('INGRESADA', 0),
        'en_proceso': por_estado.get('EN_PROCESO', 0),
        'resueltas': por_estado.get('RESUELTA', 0),
        'anuladas': por_estado.get('ANULADA', 0),
        'vencidas': qs.exclude(estado__in=['RESUELTA', 'ANULADA']).filter(fecha_compromiso__lt=hoy).count(),
        'hoy': qs.filter(fecha=hoy).count(),
    }


@login_required
def dashboard(request):
    """Un solo punto de entrada: muestra el panel que corresponde al perfil autenticado."""
    rol = rol_de(request.user)
    hoy = timezone.localdate()

    if rol == ADMINISTRADOR:
        atenciones = Atencion.objects.all()
        data = {
            'resumen': _resumen_atenciones(atenciones),
            'totales': {
                'delegaciones': Delegacion.objects.count(),
                'cargos': Cargo.objects.count(),
                'servicios': Servicio.objects.count(),
                'funcionarios': Funcionario.objects.count(),
                'usuarios': User.objects.count(),
            },
            'usuarios_por_perfil': Group.objects.filter(name__in=ROLES).annotate(n=Count('user')).order_by('name'),
            'por_delegacion': Delegacion.objects.annotate(n=Count('atenciones')).order_by('-n')[:6],
            'recientes': atenciones.select_related('servicio', 'delegacion')[:5],
        }
        return render(request, 'usuarios/dashboard_admin.html', data)

    if rol == SUPERVISOR:
        atenciones = Atencion.objects.all()
        abiertas = atenciones.exclude(estado__in=['RESUELTA', 'ANULADA'])
        data = {
            'resumen': _resumen_atenciones(atenciones),
            'vencidas': abiertas.filter(fecha_compromiso__lt=hoy).select_related('servicio', 'funcionario')[:8],
            'por_vencer': abiertas.filter(fecha_compromiso__range=(hoy, hoy + timedelta(days=3)))
                                  .select_related('servicio', 'funcionario')[:8],
            'por_servicio': Servicio.objects.annotate(
                n=Count('atenciones', filter=~Q(atenciones__estado__in=['RESUELTA', 'ANULADA']))).filter(n__gt=0).order_by('-n')[:6],
        }
        return render(request, 'usuarios/dashboard_supervisor.html', data)

    if rol == ADMINISTRATIVO:
        mias = Atencion.objects.filter(registrado_por=request.user)
        data = {
            'resumen': _resumen_atenciones(mias),
            'recientes': mias.select_related('servicio', 'delegacion')[:6],
        }
        return render(request, 'usuarios/dashboard_administrativo.html', data)

    # Usuario sin perfil: no debería ocurrir (el login lo impide), se cierra la sesión por seguridad
    logout(request)
    messages.error(request, "Tu usuario no tiene un perfil asignado.")
    return redirect('login')


# ---------------------------------------------------------------- Gestión de usuarios (solo Administrador)

@role_required(ADMINISTRADOR)
@permission_required('auth.view_user', raise_exception=True)
def listar_usuarios(request):
    q = request.GET.get('q', '').strip()
    perfil = request.GET.get('perfil', '')
    usuarios = User.objects.prefetch_related('groups').order_by('username')
    if q:
        usuarios = usuarios.filter(Q(username__icontains=q) | Q(first_name__icontains=q) |
                                   Q(last_name__icontains=q) | Q(email__icontains=q))
    if perfil in ROLES:
        usuarios = usuarios.filter(groups__name=perfil)
    pagina = Paginator(usuarios, 10).get_page(request.GET.get('page'))
    return render(request, 'usuarios/usuarios.html', {'usuarios': pagina, 'q': q, 'perfil': perfil, 'roles': ROLES})


@role_required(ADMINISTRADOR)
@permission_required('auth.add_user', raise_exception=True)
def crear_usuario(request):
    if request.method == 'POST':
        form = UsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            messages.success(request, f"Usuario {usuario.username} creado con perfil {form.cleaned_data['perfil']}.")
            return redirect('usuarios')
    else:
        form = UsuarioForm()
    return render(request, 'usuarios/usuario_form.html', {'form': form, 'titulo': 'Agregar Usuario'})


@role_required(ADMINISTRADOR)
@permission_required('auth.change_user', raise_exception=True)
def modificar_usuario(request, id):
    usuario = get_object_or_404(User, id=id)
    if request.method == 'POST':
        form = UsuarioForm(request.POST, instance=usuario)
        if form.is_valid():
            if usuario == request.user and (not form.cleaned_data['is_active'] or form.cleaned_data['perfil'] != ADMINISTRADOR):
                form.add_error(None, "No puedes desactivarte ni quitarte el perfil de Administrador a ti mismo.")
            else:
                form.save()
                if usuario == request.user and form.cleaned_data.get('password1'):
                    update_session_auth_hash(request, usuario)
                messages.success(request, f"Usuario {usuario.username} actualizado.")
                return redirect('usuarios')
    else:
        form = UsuarioForm(instance=usuario)
    return render(request, 'usuarios/usuario_form.html', {'form': form, 'titulo': 'Modificar Usuario', 'objeto': usuario})


@role_required(ADMINISTRADOR)
@permission_required('auth.delete_user', raise_exception=True)
def eliminar_usuario(request, id):
    usuario = get_object_or_404(User, id=id)
    if usuario == request.user:
        messages.error(request, "No puedes eliminar tu propia cuenta.")
        return redirect('usuarios')
    if request.method == 'POST':
        nombre = usuario.username
        usuario.delete()  # sus atenciones quedan registradas (registrado_por pasa a vacío)
        messages.success(request, f"Usuario {nombre} eliminado.")
        return redirect('usuarios')
    return render(request, 'eliminar.html', {
        'objeto': usuario, 'tipo': 'el usuario', 'volver': 'usuarios',
        'advertencia': 'Si solo quieres impedir su acceso, es mejor desactivar la cuenta.'})
