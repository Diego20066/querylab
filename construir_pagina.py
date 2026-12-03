"""Arma la carpeta docs/: QueryLab completo como sitio estático para GitHub Pages.

Uso:  python construir_pagina.py     (después: git add -A, commit y push; GitHub Pages publica solo)

La app de Flask corre dentro del navegador con Pyodide (Python en WebAssembly):
  docs/index.html     pantalla de carga
  docs/404.html       la misma pantalla: GitHub Pages la entrega en cualquier ruta (/tema/3, /ejercicios...)
  docs/querylab.js    carga Python, ejecuta la app y muestra sus páginas
  docs/app.zip        el código de la app, sus plantillas y las librerías (Flask y compañía)
  docs/static/        estilos, fuentes y app.js, servidos tal cual

Se publica en https://diego20066.github.io/querylab/. Para la raíz de un dominio: python construir_pagina.py /
"""
from __future__ import annotations

import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
SALIDA = RAIZ / "docs"
BASE = "/querylab/"  # carpeta del sitio en GitHub Pages: https://diego20066.github.io/querylab/
NAVEGADOR = RAIZ / "navegador"

# Librerías puras de Python que necesita la app (versiones fijas para que el resultado sea estable).
LIBRERIAS = ["flask==3.1.3", "werkzeug==3.1.9", "jinja2==3.1.6", "itsdangerous==2.2.0", "click==8.5.1",
             "blinker==1.9.0", "markupsafe==3.0.3"]
CODIGO = ["app.py", "db.py", "render.py"]
CARPETAS = ["contenido", "templates"]


def _agregar(z: zipfile.ZipFile, ruta: Path, nombre: str) -> None:
    info = zipfile.ZipInfo(nombre, date_time=(2026, 1, 1, 0, 0, 0))  # fecha fija: el zip no cambia si el código no cambia
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, ruta.read_bytes())


def _librerias(z: zipfile.ZipFile) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:",
                        "--platform", "win_amd64", "--python-version", "3.13", "-q", "-d", tmp, *LIBRERIAS],
                       check=True)
        for rueda in sorted(Path(tmp).glob("*.whl")):
            with zipfile.ZipFile(rueda) as w:
                for nombre in sorted(w.namelist()):
                    primera = nombre.split("/")[0]
                    # sin extensiones compiladas (markupsafe usa su versión en Python puro); los .dist-info
                    # se quedan porque Flask lee de ahí la versión de Werkzeug
                    if primera.endswith(".data") or nombre.endswith((".pyd", ".so", "/")):
                        continue
                    info = zipfile.ZipInfo(nombre, date_time=(2026, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, w.read(nombre))
            print(f"  librería {rueda.name}")


def construir(base: str = "/querylab/") -> None:
    base = "/" + base.strip("/") + "/" if base.strip("/") else "/"
    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for nombre in CODIGO:
            _agregar(z, RAIZ / nombre, nombre)
        for carpeta in CARPETAS:
            for ruta in sorted((RAIZ / carpeta).rglob("*")):
                if ruta.is_file() and "__pycache__" not in ruta.parts and ruta.suffix != ".pyc":
                    _agregar(z, ruta, ruta.relative_to(RAIZ).as_posix())
        _agregar(z, NAVEGADOR / "arranque.py", "arranque.py")
        _librerias(z)
    datos = buffer.getvalue()
    (SALIDA / "app.zip").write_bytes(datos)

    shutil.copytree(RAIZ / "static", SALIDA / "static")
    js = (NAVEGADOR / "querylab.js").read_bytes()
    (SALIDA / "querylab.js").write_bytes(js)
    version = hashlib.sha256(datos + js).hexdigest()[:12]
    html = (NAVEGADOR / "index.html").read_text(encoding="utf-8")
    html = html.replace("{{VERSION}}", version).replace("{{BASE}}", base)
    for nombre in ("index.html", "404.html"):
        (SALIDA / nombre).write_text(html, encoding="utf-8", newline="\n")
    (SALIDA / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: servir los archivos tal cual

    print(f"\nListo: {SALIDA}  (app.zip {len(datos) / 1024:.0f} KB, versión {version}, carpeta {base})")


if __name__ == "__main__":
    construir(sys.argv[1] if len(sys.argv) > 1 else BASE)
