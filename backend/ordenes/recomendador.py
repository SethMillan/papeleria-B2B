"""Recomienda el proveedor de una orden B2B: modelo entrenado + reglas de negocio.

El modelo aprende de ejemplos y a veces se equivoca. Las reglas vienen del
negocio y no se negocian: si el proveedor que prefiere el modelo no es posible
para la orden, se toma el siguiente del ranking que sí lo sea.

Este módulo es el que después usa Django (backend/). Adaptado de usar_modelo.py
(medios de transporte) del curso.

Uso desde consola:
    python recomendador.py ejemplos/caso_correccion.json
    python recomendador.py ejemplos/*.json

Uso desde código:
    from recomendador import Recomendador
    rec = Recomendador("modelo_proveedor.joblib")
    resultado = rec.recomendar({...orden...})
"""

import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

CAMPOS = [
    "categoria", "cantidad_unidades", "volumen_l", "monto_mxn", "dias_para_requerido",
    "stock_almacen", "tipo_cliente", "zona_cliente", "es_recurrente", "credito",
]

# Límites del negocio. Son los mismos que usa generar_ordenes.py.
MINIMO_MAYORISTA_MXN = 1500
DIAS_MIN_MAYORISTA = 3
MAX_UNIDADES_EXPRESS = 50
MAX_VOLUMEN_EXPRESS_L = 100
MIN_UNIDADES_FABRICANTE = 500
MIN_MONTO_FABRICANTE_MXN = 20000
DIAS_MIN_FABRICANTE = 7
CATEGORIAS_FABRICANTE = {"papel", "toner_tinta"}

PROVEEDOR_RESPALDO = "mayorista"


# --- Reglas por proveedor ---------------------------------------------------
# Cada regla recibe la orden y devuelve (es_posible, motivo). Una regla por
# proveedor (Strategy): agregar un proveedor nuevo es agregar una función al
# diccionario REGLAS, sin tocar recomendar().

def regla_almacen(o):
    if o["stock_almacen"] < o["cantidad_unidades"]:
        return False, f"solo hay {o['stock_almacen']} unidades en almacén y se piden {o['cantidad_unidades']}"
    return True, "hay stock suficiente en almacén"


def regla_mayorista(o):
    if o["monto_mxn"] < MINIMO_MAYORISTA_MXN:
        return False, f"el monto no llega al mínimo del mayorista (${MINIMO_MAYORISTA_MXN})"
    if o["dias_para_requerido"] < DIAS_MIN_MAYORISTA:
        return False, f"el mayorista tarda al menos {DIAS_MIN_MAYORISTA} días"
    return True, "cumple el mínimo de compra y hay tiempo de entrega"


def regla_express(o):
    if o["cantidad_unidades"] > MAX_UNIDADES_EXPRESS:
        return False, f"express solo surte hasta {MAX_UNIDADES_EXPRESS} unidades"
    if o["volumen_l"] > MAX_VOLUMEN_EXPRESS_L:
        return False, f"express solo lleva hasta {MAX_VOLUMEN_EXPRESS_L} L"
    if o["zona_cliente"] == "foraneo":
        return False, "express no entrega fuera de la ciudad"
    if o["categoria"] == "mobiliario_menor":
        return False, "express no maneja mobiliario"
    return True, "volumen chico dentro de la ciudad"


def regla_fabricante(o):
    if o["categoria"] not in CATEGORIAS_FABRICANTE:
        return False, "el fabricante solo surte papel y tóner"
    if o["cantidad_unidades"] < MIN_UNIDADES_FABRICANTE and o["monto_mxn"] < MIN_MONTO_FABRICANTE_MXN:
        return False, f"el fabricante pide al menos {MIN_UNIDADES_FABRICANTE} unidades o ${MIN_MONTO_FABRICANTE_MXN}"
    if o["dias_para_requerido"] < DIAS_MIN_FABRICANTE:
        return False, f"el fabricante tarda al menos {DIAS_MIN_FABRICANTE} días"
    return True, "volumen grande con tiempo suficiente"


REGLAS = {
    "almacen_propio": regla_almacen,
    "mayorista": regla_mayorista,
    "express_local": regla_express,
    "fabricante": regla_fabricante,
}


# --- Recomendador -----------------------------------------------------------

class Recomendador:
    def __init__(self, ruta_modelo="modelo_proveedor.joblib"):
        if not Path(ruta_modelo).exists():
            raise FileNotFoundError(
                f"No encuentro {ruta_modelo}. Primero entrenen el modelo con: python entrenar_arbol.py")
        self.modelo = joblib.load(ruta_modelo)

    def recomendar(self, orden):
        """Recibe una orden (diccionario con CAMPOS) y devuelve la recomendación."""
        faltan = [c for c in CAMPOS if c not in orden]
        if faltan:
            raise ValueError(f"A la orden le faltan los campos: {faltan}")
        orden = {c: orden[c] for c in CAMPOS}

        # 1. Lo que dice el modelo: probabilidad de cada proveedor, de mayor a menor.
        probabilidades = self.modelo.predict_proba(pd.DataFrame([orden]))[0]
        ranking = sorted(zip(self.modelo.classes_, probabilidades), key=lambda par: -par[1])
        proveedor_modelo = ranking[0][0]

        # 2. Revisar cada proveedor con las reglas del negocio.
        revision = []
        for proveedor, confianza in ranking:
            posible, motivo = REGLAS[proveedor](orden)
            revision.append({
                "proveedor": proveedor,
                "confianza": round(float(confianza), 3),
                "posible": posible,
                "motivo": motivo,
            })

        # 3. Tomar el primero del ranking que sí sea posible.
        elegido = next((r for r in revision if r["posible"]), None)
        if elegido is None:
            # Nadie cumple: se surte del respaldo y se avisa al cliente del retraso.
            return {
                "proveedor": PROVEEDOR_RESPALDO,
                "confianza": 0.0,
                "corregido": True,
                "proveedor_modelo": proveedor_modelo,
                "con_retraso": True,
                "explicacion": "Ningún proveedor cumple todas las condiciones; se surte del mayorista "
                               "y la entrega llegará después de la fecha requerida.",
                "ranking": revision,
            }

        corregido = elegido["proveedor"] != proveedor_modelo
        if corregido:
            descartado = revision[0]
            explicacion = (f"El modelo prefería {proveedor_modelo}, pero no es posible: "
                           f"{descartado['motivo']}. Se eligió {elegido['proveedor']}.")
        else:
            explicacion = f"Se eligió {elegido['proveedor']}: {elegido['motivo']}."

        return {
            "proveedor": elegido["proveedor"],
            "confianza": elegido["confianza"],
            "corregido": corregido,
            "proveedor_modelo": proveedor_modelo,
            "con_retraso": False,
            "explicacion": explicacion,
            "ranking": revision,
        }


def leer_ordenes(ruta):
    with open(ruta, encoding="utf-8") as archivo:
        contenido = json.load(archivo)
    return contenido if isinstance(contenido, list) else [contenido]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("archivos", nargs="+", help="archivos JSON con órdenes")
    parser.add_argument("--modelo", default="modelo_proveedor.joblib")
    parser.add_argument("--json", action="store_true", help="imprime la respuesta completa en JSON")
    args = parser.parse_args()

    try:
        rec = Recomendador(args.modelo)
    except FileNotFoundError as error:
        sys.exit(str(error))

    for ruta in args.archivos:
        for orden in leer_ordenes(ruta):
            r = rec.recomendar(orden)
            print(ruta)
            if args.json:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                marca = "  (corregido por reglas)" if r["corregido"] else ""
                print(f"  Proveedor: {r['proveedor']} (confianza {r['confianza']:.0%}){marca}")
                print(f"  {r['explicacion']}")
                for paso in r["ranking"]:
                    estado = "ok" if paso["posible"] else "no"
                    print(f"    [{estado}] {paso['proveedor']:<15} {paso['confianza']:.3f}  {paso['motivo']}")
            print()


if __name__ == "__main__":
    main()
