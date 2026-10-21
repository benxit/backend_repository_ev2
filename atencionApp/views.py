"""
Transacción operacional: Registro y seguimiento de Atenciones Ciudadanas.

Flujo completo:
  1. Registrar la atención (vecino + delegación + servicio + funcionario responsable) -> estado INGRESADA.
  2. Se genera el folio y la fecha comprometida (fecha + plazo del servicio) y el primer seguimiento.
  3. Supervisor/Administrador cambian el estado (EN_PROCESO -> RESUELTA / ANULADA) con observación.
  4. Cada cambio queda en el historial (tabla seguimientos), todo dentro de una transacción de BD.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from atencionApp.forms import AtencionForm, FiltroAtencionForm, SeguimientoForm
from atencionApp.models import Atencion, Seguimiento


def _visibles(user):
    """El perfil Administrativo solo ve las atenciones que él registró."""
    qs = Atencion.objects.select_related('delegacion', 'servicio', 'funcionario', 'registrado_por')
    if user.has_perm('atencionApp.ver_todas_atencion'):
        return qs
    return qs.filter(registrado_por=user)


@login_required
@permission_required('atencionApp.view_atencion', raise_exception=True)
def mostrar_atenciones(request):
    filtro = FiltroAtencionForm(request.GET or None)
    atenciones = _visibles(request.user)
    if filtro.is_valid():
        d = filtro.cleaned_data
        if d['q']:
            atenciones = atenciones.filter(Q(folio__icontains=d['q']) | Q(vecino_run__icontains=d['q']) |
                                           Q(vecino_nombre__icontains=d['q']))
        if d['estado']:
            atenciones = atenciones.filter(estado=d['estado'])
        if d['delegacion']:
            atenciones = atenciones.filter(delegacion=d['delegacion'])
        if d['servicio']:
            atenciones = atenciones.filter(servicio=d['servicio'])
        if d['desde']:
            atenciones = atenciones.filter(fecha__gte=d['desde'])
        if d['hasta']:
            atenciones = atenciones.filter(fecha__lte=d['hasta'])
    pagina = Paginator(atenciones, 10).get_page(request.GET.get('page'))
    return render(request, 'atencion/atenciones.html', {'atenciones': pagina, 'filtro': filtro})


@login_required
@permission_required('atencionApp.add_atencion', raise_exception=True)
def crear_atencion(request):
    form = AtencionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        # Todo o nada: si falla el historial, tampoco se guarda la atención
        with transaction.atomic():
            atencion = form.save(commit=False)
            atencion.registrado_por = request.user
            atencion.save()
            Seguimiento.objects.create(atencion=atencion, estado_nuevo='INGRESADA', usuario=request.user,
                                       observacion="Atención registrada.")
        messages.success(request, f"Atención {atencion.folio} registrada. Fecha comprometida: "
                                  f"{atencion.fecha_compromiso:%d-%m-%Y}.")
        return redirect('detalle_atencion', id=atencion.id)
    return render(request, 'atencion/atencion_form.html', {'form': form, 'titulo': 'Registrar Atención Ciudadana'})


@login_required
@permission_required('atencionApp.view_atencion', raise_exception=True)
def detalle_atencion(request, id):
    atencion = get_object_or_404(_visibles(request.user), id=id)
    puede_cambiar = request.user.has_perm('atencionApp.cambiar_estado_atencion') and not atencion.cerrada
    form = None
    if puede_cambiar:
        form = SeguimientoForm(request.POST or None, atencion=atencion)
        if request.method == 'POST' and form.is_valid():
            with transaction.atomic():
                # Se bloquea la fila: si dos supervisores la cambian a la vez, el segundo ve el estado nuevo
                actual = Atencion.objects.select_for_update().get(pk=atencion.pk)
                nuevo = form.cleaned_data['estado_nuevo']
                if nuevo not in dict(actual.estados_siguientes):
                    messages.error(request, "Ese cambio de estado ya no es posible. Recarga la página.")
                    return redirect('detalle_atencion', id=atencion.id)
                Seguimiento.objects.create(atencion=actual, estado_anterior=actual.estado, estado_nuevo=nuevo,
                                           observacion=form.cleaned_data['observacion'], usuario=request.user)
                actual.estado = nuevo
                actual.save(update_fields=['estado', 'actualizado'])
            messages.success(request, f"La atención {atencion.folio} pasó a «{actual.get_estado_display()}».")
            return redirect('detalle_atencion', id=atencion.id)
    elif request.method == 'POST':
        raise PermissionDenied
    return render(request, 'atencion/detalle.html', {
        'atencion': atencion, 'form': form,
        'seguimientos': atencion.seguimientos.select_related('usuario')})


@login_required
@permission_required('atencionApp.change_atencion', raise_exception=True)
def modificar_atencion(request, id):
    atencion = get_object_or_404(_visibles(request.user), id=id)
    if atencion.estado != 'INGRESADA':
        messages.warning(request, "Solo se pueden modificar atenciones en estado «Ingresada».")
        return redirect('detalle_atencion', id=atencion.id)
    form = AtencionForm(request.POST or None, instance=atencion)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f"Atención {atencion.folio} modificada.")
        return redirect('detalle_atencion', id=atencion.id)
    return render(request, 'atencion/atencion_form.html', {'form': form, 'titulo': f'Modificar Atención {atencion.folio}', 'atencion': atencion})


@login_required
@permission_required('atencionApp.delete_atencion', raise_exception=True)
def eliminar_atencion(request, id):
    atencion = get_object_or_404(Atencion, id=id)
    if request.method == 'POST':
        folio = atencion.folio
        atencion.delete()  # también elimina su historial (CASCADE)
        messages.success(request, f"Atención {folio} eliminada.")
        return redirect('atenciones')
    return render(request, 'eliminar.html', {
        'objeto': atencion, 'tipo': 'la atención', 'volver': 'atenciones',
        'advertencia': 'Se eliminará también su historial de seguimiento. Para conservarlo, anúlala en vez de eliminarla.'})
