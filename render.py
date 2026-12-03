"""Renderizador de texto enriquecido, seguro por construcción.

El docente escribe contenido con una sintaxis mínima. Todo el texto se escapa
primero y solo después se añaden las etiquetas HTML que genera este módulo, por
lo que el contenido nunca puede inyectar HTML ni JavaScript.

Sintaxis soportada
    ## Título            -> h2
    ### Subtítulo        -> h3
    - elemento           -> lista con viñetas
    1. elemento          -> lista numerada
    > texto              -> nota destacada
    ```sql ... ```       -> bloque de código
    | a | b |            -> tabla (la 2.ª fila |---|---| marca el encabezado)
    **negrita**  `código`
"""
from __future__ import annotations

import re

from markupsafe import Markup, escape

_SEPARADOR_TABLA = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")
_NUMERADA = re.compile(r"^\d+\.\s+(.*)$")


def render_inline(texto: str) -> Markup:
    """Negrita y código en línea. El texto se escapa antes de formatear."""
    seguro = str(escape(texto))
    partes = re.split(r"(`[^`\n]+`)", seguro)
    salida = []
    for parte in partes:
        if len(parte) > 2 and parte.startswith("`") and parte.endswith("`"):
            salida.append("<code>" + parte[1:-1] + "</code>")
        else:
            salida.append(re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", parte))
    return Markup("".join(salida))


def _celdas(linea: str) -> list[str]:
    linea = linea.strip()
    if linea.startswith("|"):
        linea = linea[1:]
    if linea.endswith("|"):
        linea = linea[:-1]
    return [c.strip() for c in linea.split("|")]


def render_rich(texto: str | None) -> Markup:
    if not texto:
        return Markup("")
    lineas = texto.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    html: list[str] = []
    i = 0
    n = len(lineas)

    def es_bloque_especial(linea: str) -> bool:
        s = linea.strip()
        return (
            s.startswith(("```", "## ", "### ", "- ", "> ", "|"))
            or bool(_NUMERADA.match(s))
        )

    while i < n:
        linea = lineas[i]
        s = linea.strip()

        if not s:
            i += 1
            continue

        # Bloque de código
        if s.startswith("```"):
            lenguaje = re.sub(r"[^a-z0-9_-]", "", s[3:].strip().lower()) or "sql"
            i += 1
            codigo = []
            while i < n and not lineas[i].strip().startswith("```"):
                codigo.append(lineas[i])
                i += 1
            i += 1  # cierra la valla
            html.append(
                f'<pre class="codigo" data-lang="{lenguaje}"><code>'
                + str(escape("\n".join(codigo)))
                + "</code></pre>"
            )
            continue

        # Encabezados
        if s.startswith("### "):
            html.append("<h3>" + str(render_inline(s[4:])) + "</h3>")
            i += 1
            continue
        if s.startswith("## "):
            html.append("<h2>" + str(render_inline(s[3:])) + "</h2>")
            i += 1
            continue

        # Nota destacada (varias líneas "> ")
        if s.startswith("> "):
            nota = []
            while i < n and lineas[i].strip().startswith("> "):
                nota.append(lineas[i].strip()[2:])
                i += 1
            html.append('<aside class="nota">' + str(render_inline(" ".join(nota))) + "</aside>")
            continue

        # Lista con viñetas
        if s.startswith("- "):
            items = []
            while i < n and lineas[i].strip().startswith("- "):
                items.append("<li>" + str(render_inline(lineas[i].strip()[2:])) + "</li>")
                i += 1
            html.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Lista numerada
        if _NUMERADA.match(s):
            items = []
            while i < n and _NUMERADA.match(lineas[i].strip()):
                m = _NUMERADA.match(lineas[i].strip())
                items.append("<li>" + str(render_inline(m.group(1))) + "</li>")
                i += 1
            html.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Tabla
        if s.startswith("|"):
            filas = []
            while i < n and lineas[i].strip().startswith("|"):
                filas.append(lineas[i].strip())
                i += 1
            con_encabezado = len(filas) > 1 and bool(_SEPARADOR_TABLA.match(filas[1]))
            cuerpo = filas[2:] if con_encabezado else filas
            partes = ['<div class="tabla-scroll"><table>']
            if con_encabezado:
                partes.append(
                    "<thead><tr>"
                    + "".join("<th>" + str(render_inline(c)) + "</th>" for c in _celdas(filas[0]))
                    + "</tr></thead>"
                )
            partes.append("<tbody>")
            for fila in cuerpo:
                partes.append(
                    "<tr>"
                    + "".join("<td>" + str(render_inline(c)) + "</td>" for c in _celdas(fila))
                    + "</tr>"
                )
            partes.append("</tbody></table></div>")
            html.append("".join(partes))
            continue

        # Párrafo (hasta línea en blanco o bloque especial)
        parrafo = [s]
        i += 1
        while i < n and lineas[i].strip() and not es_bloque_especial(lineas[i]):
            parrafo.append(lineas[i].strip())
            i += 1
        html.append("<p>" + str(render_inline(" ".join(parrafo))) + "</p>")

    return Markup("\n".join(html))
