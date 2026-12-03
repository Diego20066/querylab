"""Sube QueryLab a PythonAnywhere y la deja publicada en https://USUARIO.pythonanywhere.com

Uso: doble clic en "Subir a PythonAnywhere.bat" (o: python subir_pythonanywhere.py).
Pide tu usuario y tu token de API de PythonAnywhere; el token no se guarda en ningún archivo.
Se puede volver a ejecutar para subir cambios: reemplaza el código y conserva la base de datos
que ya esté en el servidor (las cuentas y notas que se crearon en línea).

Los videos no se suben: pesan demasiado para la cuenta gratuita.
"""
from __future__ import annotations

import getpass
import os
import re
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit("Falta la librería requests. Instálala con:  pip install requests")

RAIZ = Path(__file__).resolve().parent
CARPETA = "querylab"
EXCLUIR_DIRS = {"videos", "__pycache__", ".venv", "venv", ".git", "instance"}
EXCLUIR_ARCHIVOS = {"Publicar QueryLab.bat", "publicar.ps1", "subir_pythonanywhere.py", "Subir a PythonAnywhere.bat"}
VERSIONES = ["python313", "python312", "python311", "python310"]


def pedir(texto: str, secreto: bool = False) -> str:
    valor = (getpass.getpass if secreto else input)(texto).strip()
    if not valor:
        sys.exit("Cancelado.")
    return valor


def main() -> None:
    print("=" * 60)
    print(" Subir QueryLab a PythonAnywhere")
    print("=" * 60)
    usuario = os.environ.get("PA_USER") or pedir("Usuario de PythonAnywhere: ")
    token = os.environ.get("PA_TOKEN") or pedir("Token de API (no se ve al escribir; pega con clic derecho): ", secreto=True)
    host = os.environ.get("PA_HOST") or "www.pythonanywhere.com"  # cuentas de Europa: eu.pythonanywhere.com
    dominio = f"{usuario}.pythonanywhere.com" if host.startswith("www.") else f"{usuario}.eu.pythonanywhere.com"
    api = f"https://{host}/api/v0/user/{usuario}"
    s = requests.Session()
    s.headers["Authorization"] = f"Token {token}"
    casa = f"/home/{usuario}/{CARPETA}"

    r = s.get(f"{api}/webapps/", timeout=30)
    if r.status_code in (401, 403):
        sys.exit("El usuario o el token no son válidos. Revisa en PythonAnywhere: Account > API Token.")
    r.raise_for_status()
    existe = any(w["domain_name"] == dominio for w in r.json())

    def subir(remoto: str, contenido: bytes) -> None:
        # La API admite unas 40 peticiones por minuto: si responde 429, espera lo que pide y reintenta.
        for _ in range(10):
            resp = s.post(f"{api}/files/path{remoto}", files={"content": contenido}, timeout=120)
            if resp.status_code != 429:
                break
            m = re.search(r"(\d+)\s*second", resp.text)
            espera = int(m.group(1)) + 2 if m else 30
            print(f"  (PythonAnywhere pide esperar {espera} s por el límite de peticiones...)")
            time.sleep(espera)
        if resp.status_code not in (200, 201):
            sys.exit(f"No se pudo subir {remoto}: {resp.status_code} {resp.text[:200]}")

    # 1) Código, plantillas, estilos y contenido
    archivos = [
        p for p in RAIZ.rglob("*")
        if p.is_file()
        and not (set(p.relative_to(RAIZ).parts[:-1]) & EXCLUIR_DIRS)
        and p.name not in EXCLUIR_ARCHIVOS
        and p.suffix not in {".pyc", ".log"}
    ]
    print(f"\nSubiendo {len(archivos)} archivos...")
    for i, p in enumerate(archivos, 1):
        rel = p.relative_to(RAIZ).as_posix()
        subir(f"{casa}/{rel}", p.read_bytes())
        print(f"  [{i}/{len(archivos)}] {rel}")

    # 2) Base de datos y clave de sesión: solo la primera vez, para no pisar lo creado en línea
    if not existe:
        for nombre in ("aula.db", "secret_key"):
            local = RAIZ / "instance" / nombre
            if local.exists():
                subir(f"{casa}/instance/{nombre}", local.read_bytes())
                print(f"  instance/{nombre}")

    # 3) La aplicación web
    if not existe:
        print("\nCreando la aplicación web...")
        for version in VERSIONES:
            r = s.post(f"{api}/webapps/", data={"domain_name": dominio, "python_version": version}, timeout=60)
            if r.status_code in (200, 201):
                print(f"  creada con {version}")
                break
        else:
            sys.exit(f"No se pudo crear la aplicación web: {r.status_code} {r.text[:300]}\n"
                     "Si ya tienes otra aplicación en la cuenta gratuita, elimínala en la pestaña Web.")
        r = s.post(f"{api}/webapps/{dominio}/static_files/",
                   data={"url": "/static/", "path": f"{casa}/static"}, timeout=30)
        if r.status_code not in (200, 201):
            print(f"  aviso: no se pudo mapear /static/ ({r.status_code}); Flask los servirá igual.")
    wsgi = (
        "import os, sys\n"
        f"ruta = {casa!r}\n"
        "if ruta not in sys.path:\n"
        "    sys.path.insert(0, ruta)\n"
        "os.environ.setdefault('AULA_HTTPS', '1')\n"
        "from app import app as application\n"
    )
    subir(f"/var/www/{dominio.replace('.', '_')}_wsgi.py", wsgi.encode())
    s.patch(f"{api}/webapps/{dominio}/", data={"force_https": "true", "source_directory": casa}, timeout=30)

    # 4) Recargar
    print("\nReiniciando la página...")
    r = s.post(f"{api}/webapps/{dominio}/reload/", timeout=120)
    if r.status_code != 200:
        sys.exit(f"No se pudo reiniciar: {r.status_code} {r.text[:300]}")

    url = f"https://{dominio}"
    try:
        estado = requests.get(f"{url}/login", timeout=60).status_code
    except requests.RequestException:
        estado = None
    print("\n" + "=" * 60)
    print(" QueryLab está publicado en:")
    print(f"   {url}")
    if estado != 200:
        print(f" (respondió {estado}; si no abre, revisa el 'error log' en la pestaña Web)")
    print("=" * 60)
    print(" Funciona aunque tu laptop esté apagada. En la cuenta gratuita entra a")
    print(" PythonAnywhere > Web y pulsa 'Run until 3 months from today' cada 3 meses.")


class _Copia:
    """Muestra la salida en la ventana y la copia a un registro (sin el token, que no se imprime)."""

    def __init__(self, consola, archivo):
        self.consola, self.archivo = consola, archivo

    def write(self, texto):
        self.consola.write(texto)
        self.archivo.write(texto)
        self.archivo.flush()

    def flush(self):
        self.consola.flush()


if __name__ == "__main__":
    import tempfile
    _registro = open(Path(tempfile.gettempdir()) / "querylab-subida.log", "w", encoding="utf-8")
    sys.stdout = _Copia(sys.stdout, _registro)
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            print(f"\nERROR: {e.code}")
        raise
    except Exception as e:  # noqa: BLE001 - se muestra para poder reportarlo
        print(f"\nERROR inesperado: {type(e).__name__}: {e}")
        raise
    finally:
        if os.name == "nt" and not os.environ.get("PA_TOKEN"):
            input("\nPresiona Enter para cerrar.")
