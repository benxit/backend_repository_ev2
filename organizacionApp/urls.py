from django.urls import path

from organizacionApp import views as vorg

urlpatterns = [
    # Delegaciones
    path('delegaciones/', vorg.mostrar_delegaciones, name='delegaciones'),
    path('delegaciones/crear/', vorg.crear_delegacion, name='delegacion_add'),
    path('delegaciones/modificar/<int:id>/', vorg.modificar_delegacion, name='modificar_delegacion'),
    path('delegaciones/eliminar/<int:id>/', vorg.eliminar_delegacion, name='eliminar_delegacion'),
    # Cargos
    path('cargos/', vorg.mostrar_cargos, name='cargos'),
    path('cargos/crear/', vorg.crear_cargo, name='cargo_add'),
    path('cargos/modificar/<int:id>/', vorg.modificar_cargo, name='modificar_cargo'),
    path('cargos/eliminar/<int:id>/', vorg.eliminar_cargo, name='eliminar_cargo'),
    # Servicios
    path('servicios/', vorg.mostrar_servicios, name='servicios'),
    path('servicios/crear/', vorg.crear_servicio, name='servicio_add'),
    path('servicios/modificar/<int:id>/', vorg.modificar_servicio, name='modificar_servicio'),
    path('servicios/eliminar/<int:id>/', vorg.eliminar_servicio, name='eliminar_servicio'),
    # Funcionarios
    path('funcionarios/', vorg.mostrar_funcionarios, name='funcionarios'),
    path('funcionarios/crear/', vorg.crear_funcionario, name='funcionario_add'),
    path('funcionarios/modificar/<int:id>/', vorg.modificar_funcionario, name='modificar_funcionario'),
    path('funcionarios/eliminar/<int:id>/', vorg.eliminar_funcionario, name='eliminar_funcionario'),
]
