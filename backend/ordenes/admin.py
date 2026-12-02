from django.contrib import admin

from .models import Cliente, Orden, Producto


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("razon_social", "tipo", "zona", "credito")


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("sku", "nombre", "categoria", "precio", "stock")
    search_fields = ("nombre", "sku")


@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    list_display = ("folio", "cliente", "producto", "cantidad", "proveedor", "corregido", "creada")
    list_filter = ("proveedor", "corregido")
