"""Genera un dataset sintético de órdenes B2B con el proveedor recomendado.

Cada fila es una orden de compra que una empresa cliente (despacho, escuela,
oficina de gobierno, corporativo) le hace a la papelería. La etiqueta
(proveedor_recomendado) dice de dónde conviene surtir la orden:

    almacen_propio  -> bodega de la papelería (rápido, solo si hay stock)
    mayorista       -> distribuidor grande (barato, 3-5 días, pedido mínimo)
    express_local   -> proveedor cercano (mismo día, caro, solo volúmenes chicos)
    fabricante      -> directo de fábrica (el más barato, 7-10 días, volumen grande)

La etiqueta se calcula con reglas de negocio (qué proveedor es posible) y un
costo estimado (mercancía + envío + tiempo de espera). Después se agrega ruido
para que se parezca a decisiones humanas, que no siempre son perfectas.

Adaptado de generar_dataset.py (medios de transporte) del curso.

Uso:
    python generar_ordenes.py
    python generar_ordenes.py --filas 20000 --semilla 7 --salida ordenes.csv
    python generar_ordenes.py --faltantes 0.02   # deja celdas vacías para practicar limpieza
"""

import argparse
import csv
import math
import random

PROVEEDORES = ("almacen_propio", "mayorista", "express_local", "fabricante")

# Reglas duras de cada proveedor. Las mismas viven en el recomendador de Django.
MINIMO_MAYORISTA_MXN = 1500
DIAS_MIN_MAYORISTA = 3
MAX_UNIDADES_EXPRESS = 50
MAX_VOLUMEN_EXPRESS_L = 100
MIN_UNIDADES_FABRICANTE = 500
MIN_MONTO_FABRICANTE_MXN = 20000
DIAS_MIN_FABRICANTE = 7
CATEGORIAS_FABRICANTE = {"papel", "toner_tinta"}

# Costo de la mercancía como fracción del monto de venta y costo fijo de envío.
FACTOR_COSTO = {"almacen_propio": 0.85, "mayorista": 0.78, "express_local": 1.10, "fabricante": 0.62}
ENVIO_FIJO = {"almacen_propio": 40, "mayorista": 180, "express_local": 150, "fabricante": 900}
DIAS_ENTREGA = {"almacen_propio": 0, "mayorista": 4, "express_local": 0, "fabricante": 8}

# categoria: (peso en la muestra, precio por unidad (min, max), litros por unidad, unidades típicas)
CATEGORIAS = {
    "papel": (0.28, (90, 140), 25.0, 12),             # caja de 5000 hojas
    "toner_tinta": (0.16, (350, 1800), 2.5, 4),
    "escritura": (0.18, (15, 90), 0.4, 60),            # caja de plumas, marcadores
    "archivo": (0.14, (8, 60), 1.2, 80),               # folders, carpetas, sobres
    "limpieza_cafeteria": (0.14, (40, 250), 3.0, 20),
    "mobiliario_menor": (0.10, (300, 2500), 60.0, 3),  # sillas, archiveros chicos
}

TIPOS_CLIENTE = (("pyme", 0.45), ("corporativo", 0.20), ("gobierno", 0.15), ("escuela", 0.20))
FACTOR_VOLUMEN_CLIENTE = {"pyme": 1.0, "corporativo": 3.0, "gobierno": 2.5, "escuela": 1.8}
ZONAS = (("centro", 0.35), ("zona_industrial", 0.25), ("periferia", 0.25), ("foraneo", 0.15))
DIAS_REQUERIDO = (0, 1, 2, 3, 4, 5, 7, 10, 14)
PESOS_DIAS = (0.08, 0.12, 0.12, 0.14, 0.12, 0.12, 0.13, 0.10, 0.07)

COLUMNAS = [
    "id_orden",
    "categoria",
    "cantidad_unidades",
    "volumen_l",
    "monto_mxn",
    "dias_para_requerido",
    "stock_almacen",
    "tipo_cliente",
    "zona_cliente",
    "es_recurrente",
    "credito",
    "proveedor_recomendado",
]

COLUMNAS_CON_FALTANTES = ["volumen_l", "monto_mxn", "stock_almacen", "zona_cliente"]


def elegir(rng, opciones):
    valores, pesos = zip(*opciones)
    return rng.choices(valores, weights=pesos, k=1)[0]


def generar_orden(rng):
    categoria = rng.choices(list(CATEGORIAS), weights=[c[0] for c in CATEGORIAS.values()])[0]
    _, (precio_min, precio_max), litros, tipicas = CATEGORIAS[categoria]
    tipo_cliente = elegir(rng, TIPOS_CLIENTE)

    media = tipicas * FACTOR_VOLUMEN_CLIENTE[tipo_cliente]
    cantidad = rng.lognormvariate(math.log(media), 0.9)
    # Licitaciones o compras anuales: volúmenes enormes, sobre todo de papel y tóner
    # en corporativos y gobierno. Se planean con anticipación.
    compra_grande = categoria in CATEGORIAS_FABRICANTE and tipo_cliente in ("corporativo", "gobierno")
    licitacion = rng.random() < (0.25 if compra_grande else 0.04)
    if licitacion:
        cantidad *= rng.uniform(8, 25)
    cantidad = max(1, int(round(cantidad)))

    precio = rng.uniform(precio_min, precio_max)
    if cantidad >= 100:  # precio por volumen
        precio *= 0.92

    # El stock del almacén a veces alcanza y a veces no.
    if rng.random() < 0.55:
        stock = int(cantidad * rng.uniform(1.0, 4.0))
    else:
        stock = int(cantidad * rng.uniform(0.0, 0.95))

    recurrente = int(rng.random() < (0.55 if categoria in ("papel", "toner_tinta", "limpieza_cafeteria") else 0.2))
    dias = rng.choices(DIAS_REQUERIDO, weights=PESOS_DIAS)[0]
    if recurrente and dias < 3 and rng.random() < 0.6:
        dias = rng.choice((5, 7, 10))  # un reorden programado se pide con anticipación
    if licitacion and rng.random() < 0.7:
        dias = rng.choice((7, 10, 14))

    credito_prob = {"pyme": 0.3, "corporativo": 0.8, "gobierno": 0.9, "escuela": 0.5}[tipo_cliente]

    return {
        "categoria": categoria,
        "cantidad_unidades": cantidad,
        "volumen_l": round(cantidad * litros * rng.uniform(0.9, 1.1), 2),
        "monto_mxn": round(cantidad * precio, 2),
        "dias_para_requerido": dias,
        "stock_almacen": stock,
        "tipo_cliente": tipo_cliente,
        "zona_cliente": elegir(rng, ZONAS),
        "es_recurrente": recurrente,
        "credito": "credito_30" if rng.random() < credito_prob else "contado",
    }


def es_posible(proveedor, o):
    if proveedor == "almacen_propio":
        return o["stock_almacen"] >= o["cantidad_unidades"]
    if proveedor == "mayorista":
        return o["monto_mxn"] >= MINIMO_MAYORISTA_MXN and o["dias_para_requerido"] >= DIAS_MIN_MAYORISTA
    if proveedor == "express_local":
        return (o["cantidad_unidades"] <= MAX_UNIDADES_EXPRESS
                and o["volumen_l"] <= MAX_VOLUMEN_EXPRESS_L
                and o["zona_cliente"] != "foraneo"
                and o["categoria"] != "mobiliario_menor")
    if proveedor == "fabricante":
        return ((o["cantidad_unidades"] >= MIN_UNIDADES_FABRICANTE or o["monto_mxn"] >= MIN_MONTO_FABRICANTE_MXN)
                and o["dias_para_requerido"] >= DIAS_MIN_FABRICANTE
                and o["categoria"] in CATEGORIAS_FABRICANTE)
    return False


def costo(proveedor, o, rng):
    """Costo total estimado: mercancía + envío + tiempo de espera + ajustes. Menor es mejor."""
    monto = o["monto_mxn"]
    total = FACTOR_COSTO[proveedor] * monto + ENVIO_FIJO[proveedor]

    dias = DIAS_ENTREGA[proveedor]
    if proveedor == "almacen_propio" and o["zona_cliente"] == "foraneo":
        dias = 1
    total += dias * (40 + 0.004 * monto)

    # Vaciar el almacén deja sin producto a los demás clientes.
    if proveedor == "almacen_propio" and o["stock_almacen"] - o["cantidad_unidades"] < 0.2 * o["stock_almacen"]:
        total += 0.05 * monto
    # Los reordenes programados ya tienen precio pactado con el mayorista.
    if proveedor == "mayorista" and o["es_recurrente"]:
        total *= 0.95
    # El proveedor express cobra recargo si se le paga a crédito.
    if proveedor == "express_local" and o["credito"] == "credito_30":
        total *= 1.05

    # Ruido: dos compradores con la misma información no siempre deciden igual.
    return total * rng.gauss(1.0, 0.06)


def recomendar(o, rng, ruido_etiqueta):
    posibles = [p for p in PROVEEDORES if es_posible(p, o)]
    if not posibles:
        return "mayorista"  # nadie cumple: se surte del mayorista y se avisa al cliente del retraso
    mejor = min(posibles, key=lambda p: costo(p, o, rng))
    if len(posibles) > 1 and rng.random() < ruido_etiqueta:
        mejor = rng.choice([p for p in posibles if p != mejor])
    return mejor


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--filas", type=int, default=10000)
    parser.add_argument("--semilla", type=int, default=42)
    parser.add_argument("--ruido", type=float, default=0.03,
                        help="proporción de etiquetas cambiadas por otro proveedor posible (0.03 = 3%%)")
    parser.add_argument("--faltantes", type=float, default=0.0,
                        help="proporción de celdas vacías en algunas columnas (0.02 = 2%%)")
    parser.add_argument("--salida", default="ordenes_proveedor.csv")
    args = parser.parse_args()

    rng = random.Random(args.semilla)
    conteo = {p: 0 for p in PROVEEDORES}

    with open(args.salida, "w", newline="", encoding="utf-8") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS)
        escritor.writeheader()
        for i in range(1, args.filas + 1):
            orden = generar_orden(rng)
            proveedor = recomendar(orden, rng, args.ruido)
            conteo[proveedor] += 1

            fila = {"id_orden": f"ORD-{i:06d}", **orden, "proveedor_recomendado": proveedor}
            for columna in COLUMNAS_CON_FALTANTES:
                if rng.random() < args.faltantes:
                    fila[columna] = ""
            escritor.writerow(fila)

    print(f"Se escribieron {args.filas} filas en {args.salida}")
    for proveedor, n in conteo.items():
        print(f"  {proveedor:<15} {n:>6}  ({n / args.filas:.1%})")


if __name__ == "__main__":
    main()
