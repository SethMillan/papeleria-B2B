from django.urls import path

from . import views

urlpatterns = [
    path("productos/", views.productos),
    path("productos/<int:id>/", views.producto_detalle),
    path("clientes/", views.clientes),
    path("recomendar/", views.recomendar),
    path("ordenes/", views.ordenes),
    path("ordenes/<str:folio>/", views.orden_por_folio),
]
