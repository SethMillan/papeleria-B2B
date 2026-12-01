"""Prueba el modelo entrenado con una o varias órdenes escritas en JSON.

Muestra lo que predice el modelo SOLO (sin reglas de negocio): el proveedor,
la confianza y el ranking de alternativas. Las reglas se aplican después en el
recomendador.

Primero hay que entrenar el modelo con: python entrenar_arbol.py

Uso:
    python probar_modelo.py ejemplos/almacen_stock_suficiente.json
    python probar_modelo.py ejemplos/*.json
    python probar_modelo.py mi_orden.json --modelo modelo_proveedor.joblib

Cada archivo puede tener una orden (un objeto) o varias (una lista de objetos).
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


def leer_ordenes(ruta):
    with open(ruta, encoding="utf-8") as archivo:
        contenido = json.load(archivo)
    ordenes = contenido if isinstance(contenido, list) else [contenido]
    for orden in ordenes:
        faltan = [c for c in CAMPOS if c not in orden]
        if faltan:
            sys.exit(f"{ruta}: a la orden le faltan los campos {faltan}")
    return ordenes


def predecir(modelo, orden):
    datos = pd.DataFrame([{c: orden[c] for c in CAMPOS}])
    probabilidades = modelo.predict_proba(datos)[0]
    ranking = sorted(zip(modelo.classes_, probabilidades), key=lambda par: -par[1])
    return {
        "proveedor": ranking[0][0],
        "confianza": round(float(ranking[0][1]), 3),
        "ranking": [[p, round(float(c), 3)] for p, c in ranking],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("archivos", nargs="+", help="archivos JSON con órdenes")
    parser.add_argument("--modelo", default="modelo_proveedor.joblib")
    args = parser.parse_args()

    if not Path(args.modelo).exists():
        sys.exit(f"No encuentro {args.modelo}. Primero entrenen el modelo con: python entrenar_arbol.py")
    modelo = joblib.load(args.modelo)

    for ruta in args.archivos:
        for orden in leer_ordenes(ruta):
            r = predecir(modelo, orden)
            print(ruta)
            print(f"  Proveedor: {r['proveedor']} (confianza {r['confianza']:.0%})")
            print("  Ranking:   " + " | ".join(f"{p} {c:.3f}" for p, c in r["ranking"]))
            print()


if __name__ == "__main__":
    main()
