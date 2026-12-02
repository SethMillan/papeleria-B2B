# backend/ — API en Django

Monolito Django + SQLite con el catálogo, los clientes, las órdenes y el
recomendador de proveedor (modelo + reglas). La app Flutter solo consume este JSON.

## Instalar y correr

Desde la raíz del repo, con el `.venv` activado:

```powershell
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata datos_prueba      # 8 clientes y 24 productos
python manage.py runserver 0.0.0.0:8000
```

`0.0.0.0` deja entrar al emulador de Android (`http://10.0.2.2:8000`) y a un
celular en la misma red (`http://<IP de tu PC>:8000`). Desde el navegador:
`http://localhost:8000/api/productos/`.

Opcional, para ver los datos en `/admin/`:

```powershell
python manage.py createsuperuser
```

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/productos/` | Lista del catálogo. `?q=toner` busca por nombre, SKU o categoría. |
| GET | `/api/productos/<id>/` | Detalle de un producto. |
| GET | `/api/clientes/` | Empresas cliente (para el formulario). |
| POST | `/api/recomendar/` | Corre modelo + reglas, registra la orden y devuelve el folio. |
| GET | `/api/ordenes/` | Últimas 50 órdenes. |
| GET | `/api/ordenes/<folio>/` | Consulta una orden por folio. |

### POST `/api/recomendar/`

La app manda solo lo que elige el usuario. El servidor arma las 10 variables
del modelo con los datos del cliente (tipo, zona, crédito) y del producto
(categoría, precio, volumen, stock).

```json
{"cliente_id": 2, "producto_id": 22, "cantidad": 2, "dias_para_requerido": 0, "es_recurrente": false}
```

Respuesta (`201`), resumida:

```json
{
  "folio": "PO-1A2B3C4D",
  "cliente": {"id": 2, "razon_social": "Corporativo Industrial del Bajío", "...": "..."},
  "producto": {"id": 22, "sku": "MOB-002", "nombre": "Archivero metálico 2 gavetas", "...": "..."},
  "cantidad": 2,
  "monto": 4800.0,
  "recomendacion": {
    "proveedor": "almacen_propio",
    "confianza": 0.0,
    "corregido": true,
    "proveedor_modelo": "mayorista",
    "con_retraso": false,
    "explicacion": "El modelo prefería mayorista, pero no es posible: el mayorista tarda al menos 3 días. Se eligió almacen_propio.",
    "ranking": [{"proveedor": "mayorista", "confianza": 1.0, "posible": false, "motivo": "..."}, "..."]
  },
  "entradas": {"categoria": "mobiliario_menor", "cantidad_unidades": 2, "...": "..."}
}
```

Errores: `400` si faltan datos, `404` si el cliente, producto o folio no existe.
Todos con la forma `{"error": "mensaje"}`.

### Probar con PowerShell

```powershell
Invoke-RestMethod http://localhost:8000/api/productos/?q=papel
Invoke-RestMethod -Method Post http://localhost:8000/api/recomendar/ -ContentType "application/json" `
  -Body '{"cliente_id": 2, "producto_id": 22, "cantidad": 2, "dias_para_requerido": 0}'
Invoke-RestMethod http://localhost:8000/api/ordenes/PO-1A2B3C4D/
```

### Casos para las capturas

| cliente_id | producto_id | cantidad | días | Resultado |
|---|---|---|---|---|
| 1 | 9 (plumas) | 40 | 1 | `almacen_propio` |
| 5 | 5 (tóner HP) | 3 | 0 | `almacen_propio` |
| 2 | 2 (papel oficio) | 30 | 7 + `es_recurrente` | `mayorista` |
| 3 | 1 (papel carta) | 800 | 14 | `fabricante` |
| 4 | 19 (vasos, stock 3) | 16 | 2 | `express_local` |
| **2** | **22 (archivero, stock 2)** | **2** | **0** | **`almacen_propio`, corregido**: el modelo quería `mayorista`, pero tarda 3 días |
| 2 | 1 (papel carta) | 300 | 0 | `mayorista` con retraso: nadie puede hoy |

## Estructura

```
backend/
├── papeleria/            # settings.py, urls.py (entrada a /api/ y /admin/)
└── ordenes/
    ├── models.py         # Cliente, Producto, Orden
    ├── views.py          # endpoints JSON
    ├── urls.py           # rutas de /api/
    ├── recomendador.py   # copia de ml/recomendador.py
    ├── cors.py           # permite llamadas desde Flutter web
    ├── admin.py
    ├── fixtures/datos_prueba.json
    └── modelos_ml/modelo_proveedor.joblib   # copia de ml/
```

## Si reentrenan el modelo o cambian reglas

`recomendador.py` y `modelo_proveedor.joblib` son **copias** de lo que hay en
`ml/`, para que el backend funcione solo (por ejemplo dentro de Docker). Después
de reentrenar o cambiar una regla, vuelvan a copiarlos:

```powershell
copy ..\ml\modelo_proveedor.joblib ordenes\modelos_ml\
copy ..\ml\recomendador.py ordenes\
```
