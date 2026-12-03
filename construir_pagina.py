"""Arma QueryLab completo como sitio estático (la app de Flask corre dentro del navegador con Pyodide).

Dos destinos:

  python construir_pagina.py
      docs/  para GitHub Pages (https://diego20066.github.io/querylab/). Sin los archivos de video:
      los reproduce desde Cloudflare (VIDEOS_URL).

  python construir_pagina.py --cloudflare
      cloudflare/  para Cloudflare Pages (en la raíz del dominio), con los videos partidos en trozos
      HLS de 10 s (Cloudflare no acepta archivos de más de 25 MB). Se sube con:
          npx wrangler pages deploy cloudflare --project-name querylab --branch main --commit-dirty=true
      La carpeta pesa lo mismo que los videos y no va a git.

Qué lleva cada sitio:
  index.html / 404.html   pantalla de carga (404.html atiende cualquier ruta: /tema/3, /ejercicios...)
  querylab.js             carga Python, ejecuta la app y muestra sus páginas
  app.zip                 el código de la app, sus plantillas, las librerías y la lista de videos
  static/                 estilos, fuentes y app.js
  videos/<clase>/         (solo Cloudflare) index.m3u8 y los trozos .ts de cada clase

Los videos se convierten con ffmpeg una sola vez (sin recomprimir) y se guardan en videos_hls/.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
NAVEGADOR = RAIZ / "navegador"
VIDEOS = RAIZ / "videos"
HLS = RAIZ / "videos_hls"
EXTENSIONES_VIDEO = {".mp4", ".webm", ".m4v", ".mov"}

GITHUB = {"salida": RAIZ / "docs", "base": "/querylab/"}
CLOUDFLARE = {"salida": RAIZ / "cloudflare", "base": "/"}
# Dónde quedan publicados los videos (Cloudflare Pages); la versión de GitHub Pages los toma de aquí.
VIDEOS_URL = "https://querylab-7gg.pages.dev/videos/"

# Librerías puras de Python que necesita la app (versiones fijas para que el resultado sea estable).
LIBRERIAS = ["flask==3.1.3", "werkzeug==3.1.9", "jinja2==3.1.6", "itsdangerous==2.2.0", "click==8.5.1",
             "blinker==1.9.0", "markupsafe==3.0.3"]
CODIGO = ["app.py", "db.py", "render.py"]
CARPETAS = ["contenido", "templates"]
FECHA = (2026, 1, 1, 0, 0, 0)  # fecha fija dentro del zip: no cambia si el código no cambia


def _slug(texto: str) -> str:
    """El mismo slug que usa app.py para la dirección de cada video."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


def _escribir(z: zipfile.ZipFile, nombre: str, datos: bytes) -> None:
    info = zipfile.ZipInfo(nombre, date_time=FECHA)
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, datos)


def _librerias(z: zipfile.ZipFile) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:",
                        "--platform", "win_amd64", "--python-version", "3.13", "-q", "-d", tmp, *LIBRERIAS],
                       check=True)
        for rueda in sorted(Path(tmp).glob("*.whl")):
            with zipfile.ZipFile(rueda) as w:
                for nombre in sorted(w.namelist()):
                    # sin extensiones compiladas (markupsafe usa su versión en Python puro); los .dist-info
                    # se quedan porque Flask lee de ahí la versión de Werkzeug
                    if nombre.split("/")[0].endswith(".data") or nombre.endswith((".pyd", ".so", "/")):
                        continue
                    _escribir(z, nombre, w.read(nombre))
            print(f"  librería {rueda.name}")


def _videos() -> list[Path]:
    if not VIDEOS.is_dir():
        return []
    return sorted(p for p in VIDEOS.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONES_VIDEO)


def _ffmpeg() -> str:
    for candidato in (shutil.which("ffmpeg"),
                      Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"):
        if candidato and Path(candidato).is_file():
            return str(candidato)
    sys.exit("Falta ffmpeg para preparar los videos. Instálalo con:  winget install Gyan.FFmpeg")


def _convertir_videos() -> None:
    """Parte cada video en trozos HLS de 10 s, sin recomprimir. Solo convierte los que falten."""
    ffmpeg = None
    for video in _videos():
        destino = HLS / _slug(video.stem)
        lista = destino / "index.m3u8"
        if lista.exists() and lista.stat().st_mtime >= video.stat().st_mtime:
            continue
        ffmpeg = ffmpeg or _ffmpeg()
        if destino.exists():
            shutil.rmtree(destino)
        destino.mkdir(parents=True)
        print(f"  convirtiendo {video.name}...")
        subprocess.run([ffmpeg, "-v", "error", "-i", str(video), "-c", "copy", "-start_number", "0",
                        "-hls_time", "10", "-hls_playlist_type", "vod",
                        "-hls_segment_filename", str(destino / "t%05d.ts"), str(lista)], check=True)
        grande = max((p.stat().st_size for p in destino.glob("*.ts")), default=0)
        if grande > 24 * 1024 * 1024:
            sys.exit(f"Un trozo de {video.name} pesa {grande / 2**20:.0f} MB: Cloudflare admite hasta 25 MB.")


def construir(destino: dict, con_videos: bool) -> None:
    salida, base = destino["salida"], destino["base"]
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir()

    videos = _videos()
    url_videos = f"{base}videos/" if con_videos else VIDEOS_URL
    if con_videos:
        _convertir_videos()

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for nombre in CODIGO:
            _escribir(z, nombre, (RAIZ / nombre).read_bytes())
        for carpeta in CARPETAS:
            for ruta in sorted((RAIZ / carpeta).rglob("*")):
                if ruta.is_file() and "__pycache__" not in ruta.parts and ruta.suffix != ".pyc":
                    _escribir(z, ruta.relative_to(RAIZ).as_posix(), ruta.read_bytes())
        _escribir(z, "arranque.py", (NAVEGADOR / "arranque.py").read_bytes())
        if videos:
            lista = [{"archivo": v.name, "mb": round(v.stat().st_size / 2**20, 1)} for v in videos]
            _escribir(z, "videos.json", json.dumps({"url": url_videos, "videos": lista}, ensure_ascii=False).encode())
        _librerias(z)
    datos = buffer.getvalue()
    (salida / "app.zip").write_bytes(datos)

    shutil.copytree(RAIZ / "static", salida / "static")
    js = (NAVEGADOR / "querylab.js").read_bytes()
    (salida / "querylab.js").write_bytes(js)
    version = hashlib.sha256(datos + js).hexdigest()[:12]
    html = (NAVEGADOR / "index.html").read_text(encoding="utf-8")
    html = html.replace("{{VERSION}}", version).replace("{{BASE}}", base)
    for nombre in ("index.html", "404.html"):
        (salida / nombre).write_text(html, encoding="utf-8", newline="\n")
    (salida / ".nojekyll").write_text("", encoding="utf-8")  # GitHub Pages: servir los archivos tal cual

    if con_videos:
        shutil.copytree(HLS, salida / "videos")
        # La versión de GitHub Pages pide los videos a este sitio: hace falta permitirlo (CORS).
        (salida / "_headers").write_text(
            "/videos/*\n  Access-Control-Allow-Origin: *\n  Cache-Control: public, max-age=604800\n",
            encoding="utf-8", newline="\n")
        n = sum(1 for _ in (salida / "videos").rglob("*"))
        print(f"  videos: {len(videos)} clases en {n} archivos")

    print(f"\nListo: {salida}  (app.zip {len(datos) / 1024:.0f} KB, versión {version}, carpeta {base})")


if __name__ == "__main__":
    opciones = argparse.ArgumentParser(description="Arma QueryLab como sitio estático.")
    opciones.add_argument("--cloudflare", action="store_true",
                          help="arma cloudflare/ (raíz del dominio, con los videos) en vez de docs/")
    a = opciones.parse_args()
    construir(CLOUDFLARE if a.cloudflare else GITHUB, con_videos=a.cloudflare)
