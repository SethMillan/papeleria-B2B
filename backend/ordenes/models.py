from django.db import models


class Cliente(models.Model):
    TIPOS = [("pyme", "PyME"), ("corporativo", "Corporativo"), ("gobierno", "Gobierno"), ("escuela", "Escuela")]
    ZONAS = [("centro", "Centro"), ("zona_industrial", "Zona industrial"),
             ("periferia", "Periferia"), ("foraneo", "Foráneo")]
    CREDITOS = [("contado", "Contado"), ("credito_30", "Crédito 30 días")]

    razon_social = models.CharField(max_length=120)
    rfc = models.CharField(max_length=13)
    tipo = models.CharField(max_length=20, choices=TIPOS)
    zona = models.CharField(max_length=20, choices=ZONAS)
    credito = models.CharField(max_length=20, choices=CREDITOS, default="contado")

    def __str__(self):
        return self.razon_social

    def a_dict(self):
        return {"id": self.id, "razon_social": self.razon_social, "rfc": self.rfc,
                "tipo": self.tipo, "zona": self.zona, "credito": self.credito}


class Producto(models.Model):
    CATEGORIAS = [("papel", "Papel"), ("toner_tinta", "Tóner y tinta"), ("escritura", "Escritura"),
                  ("archivo", "Archivo"), ("limpieza_cafeteria", "Limpieza y cafetería"),
                  ("mobiliario_menor", "Mobiliario menor")]

    sku = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=120)
    categoria = models.CharField(max_length=30, choices=CATEGORIAS)
    unidad = models.CharField(max_length=30)              # caja, pieza, paquete...
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    volumen_unitario_l = models.FloatField()              # litros por unidad
    stock = models.PositiveIntegerField()                 # unidades en almacén propio

    def __str__(self):
        return f"{self.sku} · {self.nombre}"

    def a_dict(self):
        return {"id": self.id, "sku": self.sku, "nombre": self.nombre, "categoria": self.categoria,
                "unidad": self.unidad, "precio": float(self.precio),
                "volumen_unitario_l": self.volumen_unitario_l, "stock": self.stock}


class Orden(models.Model):
    folio = models.CharField(max_length=12, unique=True)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT)
    cantidad = models.PositiveIntegerField()
    dias_para_requerido = models.PositiveIntegerField()
    es_recurrente = models.BooleanField(default=False)
    monto = models.DecimalField(max_digits=12, decimal_places=2)

    # Lo que respondió el recomendador (modelo + reglas).
    entradas = models.JSONField()                         # las 10 variables que vio el modelo
    proveedor = models.CharField(max_length=20)
    confianza = models.FloatField()
    corregido = models.BooleanField()
    proveedor_modelo = models.CharField(max_length=20)
    con_retraso = models.BooleanField(default=False)
    explicacion = models.TextField()
    ranking = models.JSONField()

    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada"]

    def __str__(self):
        return f"{self.folio} · {self.cliente} · {self.proveedor}"

    def a_dict(self):
        return {
            "folio": self.folio,
            "cliente": self.cliente.a_dict(),
            "producto": self.producto.a_dict(),
            "cantidad": self.cantidad,
            "dias_para_requerido": self.dias_para_requerido,
            "es_recurrente": self.es_recurrente,
            "monto": float(self.monto),
            "creada": self.creada.isoformat(),
            "recomendacion": {
                "proveedor": self.proveedor,
                "confianza": self.confianza,
                "corregido": self.corregido,
                "proveedor_modelo": self.proveedor_modelo,
                "con_retraso": self.con_retraso,
                "explicacion": self.explicacion,
                "ranking": self.ranking,
            },
            "entradas": self.entradas,
        }
