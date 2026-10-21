"""
Mantenedores: Delegaciones, Cargos, Servicios y Funcionarios.
Cada uno permite Listar + Buscar, Crear, Modificar y Eliminar (CRUD completo) desde Django Templates.
Los permisos se exigen con @permission_required: si el perfil no lo tiene, responde 403.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import Count, ProtectedError, Q, RestrictedError
from django.shortcuts import get_object_or_404, redirect, render

from organizacionApp.choices import sectores, tipos_servicio
from organizacionApp.forms import CargoForm, DelegacionForm, FuncionarioForm, ServicioForm
from organizacionApp.models import Cargo, Delegacion, Funcionario, Servicio


def _paginar(request, queryset, por_pagina=10):
    return Paginator(queryset, por_pagina).get_page(request.GET.get('page'))


def _eliminar(request, objeto, tipo, volver):
    """Confirmación + borrado. Si el registro está en uso (RESTRICT), se avisa en vez de fallar."""
    if request.method == 'POST':
        try:
            objeto.delete()
            messages.success(request, f"Se eliminó {tipo} «{objeto}».")
        except (RestrictedError, ProtectedError):
            messages.error(request, f"No se puede eliminar {tipo} «{objeto}» porque tiene registros asociados. "
                                    "Desactívalo en su lugar.")
        return redirect(volver)
    return render(request, 'eliminar.html', {'objeto': objeto, 'tipo': tipo, 'volver': volver})


# ================================================================ Delegaciones

@login_required
@permission_required('organizacionApp.view_delegacion', raise_exception=True)
def mostrar_delegaciones(request):
    q = request.GET.get('q', '').strip()
    sector = request.GET.get('sector', '')
    delegaciones = Delegacion.objects.annotate(n_funcionarios=Count('funcionario', distinct=True)).order_by('nombre')
    if q:
        delegaciones = delegaciones.filter(Q(nombre__icontains=q) | Q(direccion__icontains=q))
    if sector:
        delegaciones = delegaciones.filter(sector=sector)
    return render(request, 'organizacion/delegaciones.html', {
        'delegaciones': _paginar(request, delegaciones), 'q': q, 'sector': sector, 'sectores': sectores})


@login_required
@permission_required('organizacionApp.add_delegacion', raise_exception=True)
def crear_delegacion(request):
    form = DelegacionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Delegación creada correctamente.")
        return redirect('delegaciones')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Agregar Delegación', 'volver': 'delegaciones'})


@login_required
@permission_required('organizacionApp.change_delegacion', raise_exception=True)
def modificar_delegacion(request, id):
    delegacion = get_object_or_404(Delegacion, id=id)
    form = DelegacionForm(request.POST or None, instance=delegacion)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Delegación modificada correctamente.")
        return redirect('delegaciones')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Modificar Delegación', 'volver': 'delegaciones', 'objeto': delegacion})


@login_required
@permission_required('organizacionApp.delete_delegacion', raise_exception=True)
def eliminar_delegacion(request, id):
    return _eliminar(request, get_object_or_404(Delegacion, id=id), 'la delegación', 'delegaciones')


# ================================================================ Cargos

@login_required
@permission_required('organizacionApp.view_cargo', raise_exception=True)
def mostrar_cargos(request):
    q = request.GET.get('q', '').strip()
    cargos = Cargo.objects.annotate(n_funcionarios=Count('funcionario')).order_by('nombre')
    if q:
        cargos = cargos.filter(Q(nombre__icontains=q) | Q(descripcion__icontains=q))
    return render(request, 'organizacion/cargos.html', {'cargos': _paginar(request, cargos), 'q': q})


@login_required
@permission_required('organizacionApp.add_cargo', raise_exception=True)
def crear_cargo(request):
    form = CargoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Cargo creado correctamente.")
        return redirect('cargos')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Agregar Cargo', 'volver': 'cargos'})


@login_required
@permission_required('organizacionApp.change_cargo', raise_exception=True)
def modificar_cargo(request, id):
    cargo = get_object_or_404(Cargo, id=id)
    form = CargoForm(request.POST or None, instance=cargo)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Cargo modificado correctamente.")
        return redirect('cargos')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Modificar Cargo', 'volver': 'cargos', 'objeto': cargo})


@login_required
@permission_required('organizacionApp.delete_cargo', raise_exception=True)
def eliminar_cargo(request, id):
    return _eliminar(request, get_object_or_404(Cargo, id=id), 'el cargo', 'cargos')


# ================================================================ Servicios

@login_required
@permission_required('organizacionApp.view_servicio', raise_exception=True)
def mostrar_servicios(request):
    q = request.GET.get('q', '').strip()
    tipo = request.GET.get('tipo', '')
    estado = request.GET.get('estado', '')
    servicios = Servicio.objects.all()
    if q:
        servicios = servicios.filter(Q(codigo__icontains=q) | Q(nombre__icontains=q) | Q(descripcion__icontains=q))
    if tipo:
        servicios = servicios.filter(tipo=tipo)
    if estado in ('1', '0'):
        servicios = servicios.filter(activo=estado == '1')
    return render(request, 'organizacion/servicios.html', {
        'servicios': _paginar(request, servicios), 'q': q, 'tipo': tipo, 'estado': estado, 'tipos': tipos_servicio})


@login_required
@permission_required('organizacionApp.add_servicio', raise_exception=True)
def crear_servicio(request):
    form = ServicioForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Servicio creado correctamente.")
        return redirect('servicios')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Agregar Servicio', 'volver': 'servicios'})


@login_required
@permission_required('organizacionApp.change_servicio', raise_exception=True)
def modificar_servicio(request, id):
    servicio = get_object_or_404(Servicio, id=id)
    form = ServicioForm(request.POST or None, instance=servicio)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, "Servicio modificado correctamente.")
        return redirect('servicios')
    return render(request, 'organizacion/form.html', {'form': form, 'titulo': 'Modificar Servicio', 'volver': 'servicios', 'objeto': servicio})


@login_required
@permission_required('organizacionApp.delete_servicio', raise_exception=True)
def eliminar_servicio(request, id):
    return _eliminar(request, get_object_or_404(Servicio, id=id), 'el servicio', 'servicios')


# ================================================================ Funcionarios (con foto)

@login_required
@permission_required('organizacionApp.view_funcionario', raise_exception=True)
def mostrar_funcionarios(request):
    q = request.GET.get('q', '').strip()
    delegacion = request.GET.get('delegacion', '')
    cargo = request.GET.get('cargo', '')
    funcionarios = Funcionario.objects.select_related('cargo', 'delegacion')
    if q:
        funcionarios = funcionarios.filter(Q(run__icontains=q) | Q(nombre__icontains=q) |
                                           Q(paterno__icontains=q) | Q(materno__icontains=q) | Q(email__icontains=q))
    if delegacion.isdigit():
        funcionarios = funcionarios.filter(delegacion_id=delegacion)
    if cargo.isdigit():
        funcionarios = funcionarios.filter(cargo_id=cargo)
    return render(request, 'organizacion/funcionarios.html', {
        'funcionarios': _paginar(request, funcionarios), 'q': q, 'delegacion': delegacion, 'cargo': cargo,
        'delegaciones': Delegacion.objects.all(), 'cargos': Cargo.objects.all()})


@login_required
@permission_required('organizacionApp.add_funcionario', raise_exception=True)
def crear_funcionario(request):
    if request.method == 'POST':
        # request.FILES trae la fotografía
        form = FuncionarioForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Funcionario creado correctamente.")
            return redirect('funcionarios')
    else:
        form = FuncionarioForm()
    return render(request, 'organizacion/funcionario_form.html', {'form': form, 'titulo': 'Agregar Funcionario'})


@login_required
@permission_required('organizacionApp.change_funcionario', raise_exception=True)
def modificar_funcionario(request, id):
    funcionario = get_object_or_404(Funcionario, id=id)
    if request.method == 'POST':
        form = FuncionarioForm(request.POST, request.FILES, instance=funcionario)
        if form.is_valid():
            form.save()
            messages.success(request, "Funcionario modificado correctamente.")
            return redirect('funcionarios')
    else:
        form = FuncionarioForm(instance=funcionario)
    return render(request, 'organizacion/funcionario_form.html', {
        'form': form, 'titulo': 'Modificar Funcionario', 'funcionario': funcionario})


@login_required
@permission_required('organizacionApp.delete_funcionario', raise_exception=True)
def eliminar_funcionario(request, id):
    return _eliminar(request, get_object_or_404(Funcionario, id=id), 'el funcionario', 'funcionarios')
