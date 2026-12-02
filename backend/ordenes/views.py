import json
import uuid
from functools import lru_cache

from django.conf import settings
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .models import Cliente, Orden, Producto
from .recomendador import Recomendador


@lru_cache(maxsize=1)
def obtener_recomendador():
    # Se carga el .joblib una sola vez, en la primera petición. Nunca se entrena aquí.
    return Recomendador(settings.MODELO_PROVEEDOR)


def error(mensaje, estado=400):
    return JsonResponse({"error": mensaje}, status=estado)


# --- Catálogo -----------------------------------------------------------------

@require_GET
def productos(request):
    """GET /api/productos/?q=toner  -> lista (con búsqueda opcional por nombre, SKU o categoría)."""
    consulta = Producto.objects.order_by("nombre")
    q = request.GET.get("q", "").strip()
    if q:
        consulta = consulta.filter(Q(nombre__icontains=q) | Q(sku__icontains=q) | Q(categoria__icontains=q))
    return JsonResponse({"productos": [p.a_dict() for p in consulta]})


@require_GET
def producto_detalle(request, id):
    """GET /api/productos/<id>/"""
    producto = Producto.objects.filter(id=id).first()
    if producto is None:
        return error("Producto no encontrado", 404)
    return JsonResponse(producto.a_dict())


@require_GET
def clientes(request):
    """GET /api/clientes/  -> para elegir la empresa en el formulario."""
    return JsonResponse({"clientes": [c.a_dict() for c in Cliente.objects.order_by("razon_social")]})


# --- Recomendación y órdenes --------------------------------------------------

@csrf_exempt
@require_POST
def recomendar(request):
    """POST /api/recomendar/

    Recibe: {"cliente_id": 1, "producto_id": 3, "cantidad": 20,
             "dias_para_requerido": 2, "es_recurrente": false}
    Arma las 10 variables del modelo con los datos del cliente y del producto,
    corre modelo + reglas, registra la orden con folio y la devuelve.
    """
    try:
        datos = json.loads(request.body or "{}")
        cliente = Cliente.objects.get(id=datos["cliente_id"])
        producto = Producto.objects.get(id=datos["producto_id"])
        cantidad = int(datos["cantidad"])
        dias = int(datos["dias_para_requerido"])
        recurrente = bool(datos.get("es_recurrente", False))
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return error("Faltan datos o tienen formato incorrecto: cliente_id, producto_id, "
                     "cantidad y dias_para_requerido son obligatorios.")
    except (Cliente.DoesNotExist, Producto.DoesNotExist):
        return error("El cliente o el producto no existen.", 404)
    if cantidad < 1 or dias < 0:
        return error("La cantidad debe ser al menos 1 y los días no pueden ser negativos.")

    monto = round(cantidad * float(producto.precio), 2)
    entradas = {
        "categoria": producto.categoria,
        "cantidad_unidades": cantidad,
        "volumen_l": round(cantidad * producto.volumen_unitario_l, 2),
        "monto_mxn": monto,
        "dias_para_requerido": dias,
        "stock_almacen": producto.stock,
        "tipo_cliente": cliente.tipo,
        "zona_cliente": cliente.zona,
        "es_recurrente": int(recurrente),
        "credito": cliente.credito,
    }

    r = obtener_recomendador().recomendar(entradas)

    orden = Orden.objects.create(
        folio="PO-" + uuid.uuid4().hex[:8].upper(),
        cliente=cliente, producto=producto, cantidad=cantidad,
        dias_para_requerido=dias, es_recurrente=recurrente, monto=monto,
        entradas=entradas,
        proveedor=r["proveedor"], confianza=r["confianza"], corregido=r["corregido"],
        proveedor_modelo=r["proveedor_modelo"], con_retraso=r["con_retraso"],
        explicacion=r["explicacion"], ranking=r["ranking"],
    )
    return JsonResponse(orden.a_dict(), status=201)


@require_GET
def ordenes(request):
    """GET /api/ordenes/  -> últimas 50 órdenes."""
    return JsonResponse({"ordenes": [o.a_dict() for o in Orden.objects.select_related("cliente", "producto")[:50]]})


@require_GET
def orden_por_folio(request, folio):
    """GET /api/ordenes/<folio>/"""
    orden = Orden.objects.select_related("cliente", "producto").filter(folio=folio.upper()).first()
    if orden is None:
        return error(f"No existe una orden con folio {folio}", 404)
    return JsonResponse(orden.a_dict())
