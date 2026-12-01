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

## Entrenar el modelo

```bash
python entrenar_arbol.py             # crea modelo_proveedor.joblib
```

Árbol de decisión (`max_depth=10`, `min_samples_leaf=5`) dentro de un `Pipeline`
con one-hot para las columnas categóricas. Se evalúa con el 20 % de las órdenes
apartadas. Resultado con la semilla por defecto:

| Clase | Precisión | Recall | F1 |
|---|---|---|---|
| almacen_propio | 0.828 | 0.741 | 0.782 |
| express_local | 0.900 | 0.853 | 0.876 |
| fabricante | 0.949 | 0.962 | 0.955 |
| mayorista | 0.851 | 0.909 | 0.879 |
| **Exactitud** | | | **85.0 %** |

La confusión más común es entre `almacen_propio` y `mayorista`: el árbol no
siempre detecta si el stock alcanza para la orden. Por eso las reglas de negocio
se vuelven a aplicar después del modelo (ver el recomendador): si el modelo
sugiere un proveedor imposible, se toma el siguiente del ranking.

> Entrenen el modelo con la misma versión de scikit-learn que usará Django
> (el mismo `.venv`); un `.joblib` cargado con otra versión puede fallar.

## Probar el modelo con un JSON

En `ejemplos/` hay órdenes listas para meter al modelo. Cada archivo tiene los
10 campos que el modelo necesita; es el mismo formato que después recibirá el
`POST` de Django.

```json
{
  "categoria": "toner_tinta",
  "cantidad_unidades": 3,
  "volumen_l": 7.5,
  "monto_mxn": 2700.0,
  "dias_para_requerido": 0,
  "stock_almacen": 0,
  "tipo_cliente": "pyme",
  "zona_cliente": "centro",
  "es_recurrente": 0,
  "credito": "contado"
}
```

Valores válidos para los campos de texto:

- `categoria`: `papel`, `toner_tinta`, `escritura`, `archivo`, `limpieza_cafeteria`, `mobiliario_menor`
- `tipo_cliente`: `pyme`, `corporativo`, `gobierno`, `escuela`
- `zona_cliente`: `centro`, `zona_industrial`, `periferia`, `foraneo`
- `credito`: `contado`, `credito_30`
- `es_recurrente`: `0` o `1`

```bash
python probar_modelo.py ejemplos/express_urgente_toner.json   # un archivo
python probar_modelo.py ejemplos/*.json                       # todos
```

Un archivo puede tener una sola orden (objeto) o varias (lista de objetos).

| Archivo | Situación | El modelo dice |
|---|---|---|
| `almacen_stock_suficiente.json` | 40 cajas de plumas, hay 150 en bodega, para mañana | `almacen_propio` (100 %) |
| `mayorista_reorden_papel.json` | Reorden mensual de 30 cajas de papel, bodega casi vacía, 7 días | `mayorista` (100 %) |
| `express_urgente_toner.json` | 3 tóners para hoy, sin stock, en el centro | `express_local` (100 %) |
| `fabricante_licitacion_gobierno.json` | Licitación de 800 cajas de papel, 14 días | `fabricante` (92 %) |
| `urgente_300_cajas_papel.json` | 300 cajas de papel para hoy, solo hay 80 | `mayorista` (100 %), nadie puede hoy |

Salida de ejemplo:

```
ejemplos/fabricante_licitacion_gobierno.json
  Proveedor: fabricante (confianza 92%)
  Ranking:   fabricante 0.922 | mayorista 0.078 | almacen_propio 0.000 | express_local 0.000
```

`probar_modelo.py` muestra solo lo que dice el modelo. Las reglas de negocio
(que pueden corregirlo) se aplican en el recomendador.
