"""Constructores de preguntas para el contenido inicial y el banco del simulador.

El parámetro `t` indica a qué tema de la unidad pertenece la pregunta del banco
(0 es el primer tema de esa unidad). Las preguntas de las actividades de cada tema
no lo necesitan: ya están dentro de su tema.
"""


def opcion(enunciado, opciones, correcta, explicacion="", t=None, puntos=1):
    return {"tipo": "opcion", "enunciado": enunciado, "opciones": opciones,
            "respuesta": correcta, "explicacion": explicacion, "puntos": puntos, "t": t}


def vf(enunciado, verdadero, explicacion="", t=None, puntos=1):
    return {"tipo": "vf", "enunciado": enunciado, "opciones": [],
            "respuesta": bool(verdadero), "explicacion": explicacion, "puntos": puntos, "t": t}


def completar(enunciado, aceptadas, explicacion="", t=None, puntos=1):
    return {"tipo": "completar", "enunciado": enunciado, "opciones": [],
            "respuesta": list(aceptadas), "explicacion": explicacion, "puntos": puntos, "t": t}


def ordenar(enunciado, items_en_orden, explicacion="", t=None, puntos=1):
    return {"tipo": "ordenar", "enunciado": enunciado, "opciones": list(items_en_orden),
            "respuesta": None, "explicacion": explicacion, "puntos": puntos, "t": t}
