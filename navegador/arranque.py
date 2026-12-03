"""Arranque de QueryLab dentro del navegador (Pyodide).

La página estática (Cloudflare Pages) carga Python compilado a WebAssembly, descomprime
la app en /app y la ejecuta con el cliente de pruebas de Flask: cada clic o formulario
de la página se convierte en una petición a la app, que responde con el HTML de siempre.
La base de datos SQLite vive en el navegador de cada persona (se guarda en IndexedDB).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import sys

# ---------------------------------------------------------------- contraseñas sin OpenSSL
# Pyodide no trae hashlib.scrypt ni hashlib.pbkdf2_hmac (dependen de OpenSSL). Se agrega
# PBKDF2-HMAC en Python puro y las contraseñas nuevas se guardan con pbkdf2:sha256.

def _pbkdf2_hmac(hash_name: str, password: bytes, salt: bytes, iterations: int, dklen: int | None = None) -> bytes:
    interno = hmac.new(password, digestmod=hash_name)
    tam = interno.digest_size
    dklen = dklen or tam
    salida = b""
    bloque = 1
    while len(salida) < dklen:
        h = interno.copy()
        h.update(salt + bloque.to_bytes(4, "big"))
        u = h.digest()
        acumulado = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            h = interno.copy()
            h.update(u)
            u = h.digest()
            acumulado ^= int.from_bytes(u, "big")
        salida += acumulado.to_bytes(tam, "big")
        bloque += 1
    return salida[:dklen]


if not hasattr(hashlib, "pbkdf2_hmac"):
    hashlib.pbkdf2_hmac = _pbkdf2_hmac

import werkzeug.security as _seguridad  # noqa: E402

_generar_original = _seguridad.generate_password_hash


def _generar(password: str, method: str = "pbkdf2:sha256:20000", salt_length: int = 16) -> str:
    if method.startswith("scrypt"):
        method = "pbkdf2:sha256:20000"
    return _generar_original(password, method, salt_length)


_seguridad.generate_password_hash = _generar

# ---------------------------------------------------------------- la app

os.environ["AULA_NAVEGADOR"] = "1"
os.environ.setdefault("AULA_VIDEOS", "/sin-videos")
# Videos: si la página se armó con videos, videos.json trae la lista y la URL de sus trozos HLS.
if os.path.exists("/app/videos.json"):
    import json as _json
    with open("/app/videos.json", encoding="utf-8") as _f:
        _cfg = _json.load(_f)
    with open("/app/videos_lista.json", "w", encoding="utf-8") as _f:
        _json.dump(_cfg["videos"], _f)
    os.environ["AULA_VIDEOS_LISTA"] = "/app/videos_lista.json"
    os.environ["AULA_VIDEOS_HLS"] = _cfg["url"]
sys.path.insert(0, "/app")
os.chdir("/app")

import app as _aula  # noqa: E402  (crea la base de datos la primera vez)
from werkzeug.datastructures import MultiDict  # noqa: E402

_cliente = _aula.app.test_client()


def poner_sesion(valor: str) -> None:
    """Restaura la cookie de sesión guardada en el navegador."""
    if valor:
        _cliente.set_cookie("session", valor)


def pedir(metodo: str, ruta: str, campos=None, base: str = "") -> dict:
    """Una petición a la app. Devuelve el HTML (o el archivo) y la cookie de sesión.

    `base` es la carpeta donde está publicada la página (p. ej. /querylab en GitHub Pages):
    Flask la recibe como SCRIPT_NAME y la antepone a todos los enlaces que genera.
    """
    datos = MultiDict([(str(k), str(v)) for k, v in campos]) if campos else None
    r = _cliente.open(ruta, method=metodo, data=datos, follow_redirects=True,
                      base_url="http://localhost" + base.rstrip("/"))
    url = r.request.script_root + r.request.path
    if r.request.query_string:
        url += "?" + r.request.query_string.decode()
    cookie = _cliente.get_cookie("session")
    html = r.mimetype == "text/html"
    return {
        "estado": r.status_code,
        "url": url,
        "tipo": r.mimetype,
        "html": r.get_data(as_text=True) if html else "",
        "datos": b"" if html else r.get_data(),
        "adjunto": r.headers.get("Content-Disposition", ""),
        "sesion": cookie.value if cookie else "",
    }
