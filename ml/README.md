# ml/ — Recomendador de proveedor

Dataset sintético y scripts para entrenar el modelo que decide **de qué proveedor
se surte una orden B2B** de la papelería.

## Clases (`proveedor_recomendado`)

| Clase | Qué es | Regla para que sea posible |
|---|---|---|
| `almacen_propio` | Bodega de la papelería | `stock_almacen >= cantidad_unidades` |
| `mayorista` | Distribuidor grande, 3–5 días | `monto_mxn >= 1500` y `dias_para_requerido >= 3` |
| `express_local` | Proveedor cercano, mismo día | `cantidad <= 50`, `volumen_l <= 100`, zona ≠ `foraneo`, no mobiliario |
| `fabricante` | Directo de fábrica, 7–10 días | (`cantidad >= 500` o `monto >= 20000`), `dias >= 7`, solo papel o tóner |

Si ningún proveedor cumple, la orden se surte del `mayorista` y se avisa del retraso.

## Diccionario de datos

| Columna | Tipo | Descripción |
|---|---|---|
| `id_orden` | texto | Identificador (`ORD-000001`). No se usa para entrenar. |
| `categoria` | categoría | `papel`, `toner_tinta`, `escritura`, `archivo`, `limpieza_cafeteria`, `mobiliario_menor` |
| `cantidad_unidades` | entero | Unidades pedidas (cajas, piezas, paquetes). |
| `volumen_l` | número | Volumen total de la orden en litros. |
| `monto_mxn` | número | Monto de la orden en pesos. |
| `dias_para_requerido` | entero | Días hasta la fecha en que el cliente la necesita (0 = hoy). |
| `stock_almacen` | entero | Unidades disponibles del producto en la bodega. |
| `tipo_cliente` | categoría | `pyme`, `corporativo`, `gobierno`, `escuela` |
| `zona_cliente` | categoría | `centro`, `zona_industrial`, `periferia`, `foraneo` |
| `es_recurrente` | 0 / 1 | 1 si la orden viene de un reorden programado. |
| `credito` | categoría | `contado` o `credito_30` |
| `proveedor_recomendado` | categoría | **Etiqueta a predecir.** |

## Uso

```bash
pip install -r requirements.txt
python generar_ordenes.py            # crea ordenes_proveedor.csv (10 000 órdenes)
```

Con la configuración por defecto quedan así las etiquetas:

| Proveedor | Órdenes | % |
|---|---|---|
| mayorista | 5611 | 56.1 % |
| almacen_propio | 3422 | 34.2 % |
| express_local | 578 | 5.8 % |
| fabricante | 389 | 3.9 % |

`fabricante` es minoritaria a propósito: solo conviene en compras muy grandes y planeadas.
