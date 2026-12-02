"""Permite que la app Flutter corriendo en el navegador (otro puerto) llame a la API.

Solo para desarrollo. En el emulador o el celular no hace falta, pero no estorba.
"""

from django.http import HttpResponse


class PermitirFlutterWeb:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # El navegador pregunta primero con OPTIONS si puede hacer el POST.
        respuesta = HttpResponse() if request.method == "OPTIONS" else self.get_response(request)
        respuesta["Access-Control-Allow-Origin"] = "*"
        respuesta["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        respuesta["Access-Control-Allow-Headers"] = "Content-Type"
        return respuesta
