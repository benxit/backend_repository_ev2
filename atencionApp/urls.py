from django.urls import path

from atencionApp import views as vatencion

urlpatterns = [
    path('', vatencion.mostrar_atenciones, name='atenciones'),
    path('registrar/', vatencion.crear_atencion, name='atencion_add'),
    path('<int:id>/', vatencion.detalle_atencion, name='detalle_atencion'),
    path('modificar/<int:id>/', vatencion.modificar_atencion, name='modificar_atencion'),
    path('eliminar/<int:id>/', vatencion.eliminar_atencion, name='eliminar_atencion'),
]
