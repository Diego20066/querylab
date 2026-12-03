"""Aula BD: plataforma de estudio de Administración de Base de Datos (SQL Server).

Ejecuta:  python app.py     y abre http://127.0.0.1:5000
"""
from __future__ import annotations

import csv
import io
import json
import os
import random
import re
import secrets
import sqlite3
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, send_from_directory, session, url_for)
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

import db as esquema
from contenido import BANCOS, UNIDADES
from contenido import ejercicios as EJ
from contenido.examen import EXAMEN
from render import render_inline, render_rich

BASE_DIR = Path(__file__).resolve().parent
INSTANCIA = BASE_DIR / "instance"
INSTANCIA.mkdir(exist_ok=True)
RUTA_BD = Path(os.environ.get("AULA_DB", INSTANCIA / "aula.db"))
VIDEOS_DIR = Path(os.environ.get("AULA_VIDEOS", BASE_DIR / "videos"))
DESFASE_HORARIO = int(os.environ.get("AULA_UTC_OFFSET", "-5"))  # Ecuador: UTC-5

PREGUNTAS_POR_TEST = 15

# Cuentas que se crean la primera vez. La contraseña se puede cambiar desde
# Administración > Usuarios, o definirla antes del primer arranque con la
# variable de entorno correspondiente.
CUENTAS_INICIALES = [
    ("dmoreirai", "Administrador", "admin", "AULA_CLAVE_ADMIN", "unemi2006"),
    ("obermeo", "Administrador", "admin", "AULA_CLAVE_OBERMEO", "unemi2026"),
]

ROLES = {"admin": "Administrador", "alumno": "Alumno"}
STAFF = ("admin",)

app = Flask(__name__)


def _clave_secreta() -> str:
    clave = os.environ.get("AULA_SECRET_KEY")
    if clave:
        return clave
    archivo = INSTANCIA / "secret_key"
    if archivo.exists():
        return archivo.read_text().strip()
    clave = secrets.token_hex(32)
    archivo.write_text(clave)
    try:
        os.chmod(archivo, 0o600)
    except OSError:
        pass
    return clave


app.config.update(
    SECRET_KEY=_clave_secreta(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("AULA_HTTPS") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)

# ---------------------------------------------------------------- base de datos


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(RUTA_BD)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def cerrar_db(_exc):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def q(sql: str, args: tuple = (), one: bool = False):
    filas = get_db().execute(sql, args).fetchall()
    if one:
        return filas[0] if filas else None
    return filas


def run(sql: str, args: tuple = ()) -> sqlite3.Cursor:
    conexion = get_db()
    cursor = conexion.execute(sql, args)
    conexion.commit()
    return cursor


def ahora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _a_utc(iso: str) -> datetime:
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)


def guardar_preguntas(conexion: sqlite3.Connection, actividad_id: int, preguntas: list[dict]) -> None:
    conexion.execute("DELETE FROM preguntas WHERE actividad_id = ?", (actividad_id,))
    for orden, p in enumerate(preguntas, 1):
        conexion.execute(
            "INSERT INTO preguntas (actividad_id, orden, tipo, contexto, enunciado, opciones, respuesta, explicacion, puntos)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (
                actividad_id, orden, p["tipo"], p.get("contexto", ""), p["enunciado"],
                json.dumps(p.get("opciones") or [], ensure_ascii=False),
                json.dumps(p.get("respuesta"), ensure_ascii=False),
                p.get("explicacion", ""), float(p.get("puntos", 1)),
            ),
        )


def guardar_en_banco(conexion, unidad_id: int, tema_id: int | None, p: dict, creada_por: int | None = None) -> int:
    cur = conexion.execute(
        "INSERT INTO banco (unidad_id, tema_id, tipo, contexto, enunciado, opciones, respuesta, explicacion, puntos, creada_por)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (
            unidad_id, tema_id, p["tipo"], p.get("contexto", ""), p["enunciado"],
            json.dumps(p.get("opciones") or [], ensure_ascii=False),
            json.dumps(p.get("respuesta"), ensure_ascii=False),
            p.get("explicacion", ""), float(p.get("puntos", 1)), creada_por,
        ),
    )
    return cur.lastrowid


def sembrar_contenido(conexion: sqlite3.Connection) -> None:
    """Carga las unidades, temas, repasos, actividades y el banco del simulador."""
    marca = ahora()
    for unidad in UNIDADES:
        cur = conexion.execute(
            "INSERT INTO unidades (numero, titulo, descripcion) VALUES (?, ?, ?)",
            (unidad["numero"], unidad["titulo"], unidad["descripcion"]),
        )
        unidad_id = cur.lastrowid
        ids_temas = []
        for orden, tema in enumerate(unidad["temas"], 1):
            cur = conexion.execute(
                "INSERT INTO temas (unidad_id, orden, titulo, objetivo, contenido, fuente) VALUES (?,?,?,?,?,?)",
                (unidad_id, orden, tema["titulo"], tema["objetivo"], tema["contenido"].strip(), tema.get("fuente", "")),
            )
            tema_id = cur.lastrowid
            ids_temas.append(tema_id)
            for n, (pregunta, respuesta) in enumerate(tema["repasos"], 1):
                conexion.execute(
                    "INSERT INTO repasos (tema_id, orden, pregunta, respuesta) VALUES (?,?,?,?)",
                    (tema_id, n, pregunta, respuesta),
                )
            for actividad in tema["actividades"]:
                cur = conexion.execute(
                    "INSERT INTO actividades (tema_id, titulo, descripcion, creada) VALUES (?,?,?,?)",
                    (tema_id, actividad["titulo"], actividad["descripcion"], marca),
                )
                guardar_preguntas(conexion, cur.lastrowid, actividad["preguntas"])
                # Las preguntas de las actividades también alimentan el simulador.
                for p in actividad["preguntas"]:
                    guardar_en_banco(conexion, unidad_id, tema_id, p)
        for p in BANCOS.get(unidad["numero"], []):
            indice = p.get("t")
            tema_id = ids_temas[indice] if isinstance(indice, int) and 0 <= indice < len(ids_temas) else None
            guardar_en_banco(conexion, unidad_id, tema_id, p)
    conexion.commit()


def guardar_en_examen(conexion, numero: int, p: dict, creada_por: int | None = None) -> int:
    cur = conexion.execute(
        "INSERT INTO examen (numero, tipo, contexto, enunciado, opciones, respuesta, explicacion, puntos, creada_por)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (
            numero, p["tipo"], p.get("contexto", ""), p["enunciado"],
            json.dumps(p.get("opciones") or [], ensure_ascii=False),
            json.dumps(p.get("respuesta"), ensure_ascii=False),
            p.get("explicacion", ""), float(p.get("puntos", 1)), creada_por,
        ),
    )
    return cur.lastrowid


def sembrar_examen(conexion: sqlite3.Connection) -> None:
    """Carga las preguntas del examen de la materia."""
    for p in EXAMEN:
        guardar_en_examen(conexion, p["numero"], p)
    conexion.commit()


def preparar_bd() -> None:
    """Crea el esquema, carga el contenido inicial y las cuentas iniciales."""
    conexion = sqlite3.connect(RUTA_BD)
    conexion.row_factory = sqlite3.Row
    for aviso in esquema.migrar(conexion):
        print(f"[aula-bd] {aviso}")
    conexion.executescript(esquema.ESQUEMA)
    if conexion.execute("SELECT COUNT(*) FROM unidades").fetchone()[0] == 0:
        sembrar_contenido(conexion)
    if conexion.execute("SELECT COUNT(*) FROM examen").fetchone()[0] == 0:
        sembrar_examen(conexion)
    nuevas = []
    for usuario, nombre, rol, variable, por_defecto in CUENTAS_INICIALES:
        if conexion.execute("SELECT 1 FROM users WHERE username = ?", (usuario,)).fetchone():
            continue
        clave = os.environ.get(variable) or por_defecto
        conexion.execute(
            "INSERT INTO users (username, nombre, password_hash, rol, creado) VALUES (?,?,?,?,?)",
            (usuario, nombre, generate_password_hash(clave), rol, ahora()),
        )
        nuevas.append((ROLES[rol], usuario, clave))
    if nuevas:
        conexion.commit()
        print("\n" + "=" * 62)
        print(" Cuentas creadas en este primer arranque:")
        for rol, usuario, clave in nuevas:
            print(f"   {rol:14} usuario: {usuario:12} contraseña: {clave}")
        print(" Cámbialas desde Administración > Usuarios al entrar.")
        print("=" * 62 + "\n")
    conexion.commit()
    conexion.close()


# ---------------------------------------------------------------- seguridad


def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def proteger_csrf():
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        enviado = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        esperado = session.get("csrf", "")
        if not esperado or not secrets.compare_digest(enviado.encode(), esperado.encode()):
            abort(400, "La sesión del formulario venció. Recarga la página e inténtalo de nuevo.")


@app.before_request
def cargar_usuario():
    g.user = None
    uid = session.get("uid")
    if uid:
        g.user = q("SELECT id, username, nombre, rol FROM users WHERE id = ?", (uid,), one=True)
        if g.user is None:
            session.clear()


@app.after_request
def cabeceras(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    if request.endpoint != "static":
        resp.headers["Cache-Control"] = "no-store"
    return resp


def login_required(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return vista(*args, **kwargs)
    return envoltura


def roles_required(*roles):
    """Restringe una vista a ciertos roles."""
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(*args, **kwargs):
            if g.user["rol"] not in roles:
                abort(403, "Esta sección es solo para el administrador.")
            return vista(*args, **kwargs)
        return envoltura
    return decorador


staff_required = roles_required(*STAFF)
admin_required = roles_required("admin")


def destino_seguro(url: str | None) -> str | None:
    if not url or not url.startswith("/") or url.startswith("//") or "\\" in url:
        return None
    return url


_FALLOS: dict[tuple[str, str], tuple[int, float]] = {}
_MAX_FALLOS = 5
_BLOQUEO_SEG = 60
_HASH_FALSO = generate_password_hash("sin-usuario")


def _clave_fallo(usuario: str) -> tuple[str, str]:
    return (request.remote_addr or "?", usuario.lower())


# ---------------------------------------------------------------- filtros y contexto


@app.template_filter("rich")
def filtro_rich(texto):
    return render_rich(texto)


@app.template_filter("inline")
def filtro_inline(texto):
    return render_inline(texto or "")


@app.template_filter("fecha")
def filtro_fecha(iso):
    if not iso:
        return ""
    try:
        dt = _a_utc(iso)
    except ValueError:
        return iso
    return dt.astimezone(timezone(timedelta(hours=DESFASE_HORARIO))).strftime("%d/%m/%Y %H:%M")


@app.template_filter("nota")
def filtro_nota(valor):
    if valor is None:
        return "—"
    return f"{valor:.2f}".rstrip("0").rstrip(".") if valor % 1 else f"{int(valor)}"


@app.template_filter("duracion")
def filtro_duracion(segundos):
    if not segundos:
        return "—"
    return f"{int(segundos) // 60}:{int(segundos) % 60:02d}"


def nota10(puntaje: float, maximo: float) -> float:
    return round(puntaje * 10.0 / maximo, 2) if maximo else 0.0


app.jinja_env.globals["nota10"] = nota10
app.jinja_env.globals["ROLES"] = ROLES
app.jinja_env.globals["ejercicios_titulos"] = {n: t["titulo"] for n, t in EJ.TESTS.items()}
app.jinja_env.globals["ejercicios_nombres"] = {n: t["nombre"] for n, t in EJ.TESTS.items()}


@app.context_processor
def contexto():
    arbol = []
    if g.get("user"):
        unidades = q("SELECT id, numero, titulo FROM unidades ORDER BY numero, id")
        temas = q("SELECT id, unidad_id, titulo FROM temas ORDER BY unidad_id, orden, id")
        por_unidad: dict[int, list] = {}
        for t in temas:
            por_unidad.setdefault(t["unidad_id"], []).append(t)
        arbol = [(u, por_unidad.get(u["id"], [])) for u in unidades]
    usuario = g.get("user")
    return {
        "user": usuario,
        "arbol": arbol,
        "numero_de_unidad": {u["id"]: u["numero"] for u, _ in arbol},
        "es_staff": bool(usuario) and usuario["rol"] in STAFF,
        "es_admin": bool(usuario) and usuario["rol"] == "admin",
        "modo_navegador": os.environ.get("AULA_NAVEGADOR") == "1",
    }


@app.errorhandler(HTTPException)
def manejar_error(error: HTTPException):
    return render_template("error.html", codigo=error.code, mensaje=error.description), error.code


# ---------------------------------------------------------------- autenticación

_USUARIO_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("inicio"))
    if request.method == "POST":
        usuario = request.form.get("username", "").strip()
        clave = request.form.get("password", "")
        llave = _clave_fallo(usuario)
        n, hasta = _FALLOS.get(llave, (0, 0.0))
        if n >= _MAX_FALLOS and hasta > time.time():
            flash("Demasiados intentos. Espera un minuto antes de volver a intentar.", "error")
            return render_template("login.html"), 429
        fila = q("SELECT * FROM users WHERE username = ?", (usuario,), one=True)
        valido = check_password_hash(fila["password_hash"] if fila else _HASH_FALSO, clave)
        if fila and valido:
            _FALLOS.pop(llave, None)
            session.clear()
            session["uid"] = fila["id"]
            session.permanent = True
            destino = destino_seguro(request.args.get("next"))
            return redirect(destino or url_for("inicio"))
        n = n + 1 if hasta > time.time() or n < _MAX_FALLOS else 1
        _FALLOS[llave] = (n, time.time() + _BLOQUEO_SEG)
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html")


@app.route("/registro", methods=["GET", "POST"])
def registro():
    if g.user:
        return redirect(url_for("inicio"))
    datos = {"nombre": "", "username": ""}
    if request.method == "POST":
        datos["nombre"] = request.form.get("nombre", "").strip()
        datos["username"] = request.form.get("username", "").strip()
        clave = request.form.get("password", "")
        confirmar = request.form.get("password2", "")
        errores = validar_cuenta(datos["nombre"], datos["username"], clave, confirmar)
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            cur = run(
                "INSERT INTO users (username, nombre, password_hash, rol, creado) VALUES (?,?,?,?,?)",
                (datos["username"], datos["nombre"], generate_password_hash(clave), "alumno", ahora()),
            )
            session.clear()
            session["uid"] = cur.lastrowid
            session.permanent = True
            flash("Cuenta creada. ¡Bienvenido!", "ok")
            return redirect(url_for("inicio"))
    return render_template("registro.html", datos=datos)


def validar_cuenta(nombre: str, usuario: str, clave: str, confirmar: str | None = None) -> list[str]:
    errores = []
    if not nombre or len(nombre) > 80:
        errores.append("Escribe tu nombre completo (máximo 80 caracteres).")
    if not _USUARIO_RE.match(usuario):
        errores.append("El usuario debe tener de 3 a 30 caracteres: letras, números, punto, guion o guion bajo.")
    elif q("SELECT 1 FROM users WHERE username = ?", (usuario,), one=True):
        errores.append("Ese usuario ya existe. Elige otro.")
    if len(clave) < 8:
        errores.append("La contraseña debe tener al menos 8 caracteres.")
    if confirmar is not None and clave != confirmar:
        errores.append("Las contraseñas no coinciden.")
    return errores


@app.route("/salir", methods=["POST"])
def salir():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------- contenido


@app.route("/")
@login_required
def inicio():
    unidades = q(
        """
        SELECT u.*,
          (SELECT COUNT(*) FROM temas t WHERE t.unidad_id = u.id) AS n_temas,
          (SELECT COUNT(*) FROM actividades a JOIN temas t ON t.id = a.tema_id WHERE t.unidad_id = u.id) AS n_act,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id) AS n_banco,
          (SELECT COUNT(*) FROM vistos v JOIN temas t ON t.id = v.tema_id
             WHERE t.unidad_id = u.id AND v.user_id = ?) AS n_vistos
        FROM unidades u ORDER BY u.numero, u.id
        """,
        (g.user["id"],),
    )
    resumen = None
    if g.user["rol"] == "alumno":
        act = q(
            """SELECT COUNT(DISTINCT actividad_id) AS hechas,
                      AVG(mejor) AS promedio FROM (
                 SELECT actividad_id, MAX(puntaje * 10.0 / maximo) AS mejor
                 FROM intentos WHERE user_id = ? AND maximo > 0 GROUP BY actividad_id)""",
            (g.user["id"],), one=True,
        )
        sim = q(
            "SELECT COUNT(*) AS n, MAX(puntaje * 10.0 / maximo) AS mejor FROM sim_intentos WHERE user_id = ? AND maximo > 0",
            (g.user["id"],), one=True,
        )
        resumen = {"hechas": act["hechas"], "promedio": act["promedio"], "sim": sim["n"], "mejor_sim": sim["mejor"]}
    return render_template("inicio.html", unidades=unidades, resumen=resumen, active_section="inicio")


@app.route("/unidad/<int:unidad_id>")
@login_required
def unidad(unidad_id: int):
    u = q("SELECT * FROM unidades WHERE id = ?", (unidad_id,), one=True) or abort(404, "No existe esa unidad.")
    temas = q(
        """
        SELECT t.*,
          (SELECT COUNT(*) FROM actividades a WHERE a.tema_id = t.id) AS n_act,
          (SELECT COUNT(*) FROM banco b WHERE b.tema_id = t.id) AS n_banco,
          (SELECT COUNT(*) FROM vistos v WHERE v.tema_id = t.id AND v.user_id = ?) AS visto
        FROM temas t WHERE t.unidad_id = ? ORDER BY t.orden, t.id
        """,
        (g.user["id"], unidad_id),
    )
    banco = q("SELECT COUNT(*) AS n FROM banco WHERE unidad_id = ?", (unidad_id,), one=True)["n"]
    return render_template("unidad.html", u=u, temas=temas, n_banco=banco,
                           n_tests=cuantos_tests(banco), active_unit=unidad_id)


@app.route("/tema/<int:tema_id>")
@login_required
def tema(tema_id: int):
    t = q(
        "SELECT t.*, u.numero AS u_numero, u.titulo AS u_titulo FROM temas t JOIN unidades u ON u.id = t.unidad_id WHERE t.id = ?",
        (tema_id,), one=True,
    ) or abort(404, "No existe ese tema.")
    if g.user["rol"] == "alumno":
        run("INSERT OR IGNORE INTO vistos (user_id, tema_id, creado) VALUES (?,?,?)", (g.user["id"], tema_id, ahora()))
    repasos = q("SELECT * FROM repasos WHERE tema_id = ? ORDER BY orden, id", (tema_id,))
    actividades = q(
        """
        SELECT a.*,
          (SELECT COUNT(*) FROM preguntas p WHERE p.actividad_id = a.id) AS n_preg,
          (SELECT MAX(i.puntaje * 10.0 / i.maximo) FROM intentos i
             WHERE i.actividad_id = a.id AND i.user_id = ? AND i.maximo > 0) AS mejor,
          (SELECT COUNT(*) FROM intentos i WHERE i.actividad_id = a.id AND i.user_id = ?) AS n_intentos
        FROM actividades a WHERE a.tema_id = ? ORDER BY a.id
        """,
        (g.user["id"], g.user["id"], tema_id),
    )
    orden = q("SELECT t.id FROM temas t JOIN unidades u ON u.id = t.unidad_id ORDER BY u.numero, u.id, t.orden, t.id")
    ids = [fila["id"] for fila in orden]
    pos = ids.index(tema_id)
    anterior = q("SELECT id, titulo FROM temas WHERE id = ?", (ids[pos - 1],), one=True) if pos > 0 else None
    siguiente = q("SELECT id, titulo FROM temas WHERE id = ?", (ids[pos + 1],), one=True) if pos < len(ids) - 1 else None
    videos_tema = [v for v in listar_videos() if any(x["id"] == tema_id for x in v["temas"])]
    return render_template(
        "tema.html", t=t, repasos=repasos, actividades=actividades, videos_tema=videos_tema,
        anterior=anterior, siguiente=siguiente, active_unit=t["unidad_id"], active_tema=tema_id,
    )


# ---------------------------------------------------------------- videos de clase
#
# Los videos se leen de la carpeta videos/ (o de AULA_VIDEOS). El número que lleva el
# nombre del archivo es la semana de la clase: «clase 3.mp4» es la semana 3 y se enlaza
# con el tema que viene de la presentación S3; «clase semana 4 y 5.mp4» cubre S4 y S5.

EXTENSIONES_VIDEO = {".mp4": "video/mp4", ".webm": "video/webm", ".m4v": "video/mp4", ".mov": "video/quicktime"}


def _slug(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", texto).strip("-")


def _titulo_video(semanas: list[int], nombre: str) -> str:
    if not semanas:
        return nombre[:1].upper() + nombre[1:]
    if len(semanas) == 1:
        return f"Clase {semanas[0]}"
    return "Clase de las semanas " + ", ".join(map(str, semanas[:-1])) + f" y {semanas[-1]}"


def _archivos_video() -> list[tuple[str, float]]:
    """(nombre del archivo, tamaño en MB) de cada video.

    En la versión del navegador no hay carpeta de videos: la lista viene en un JSON
    (AULA_VIDEOS_LISTA) y los videos se reproducen por streaming HLS desde AULA_VIDEOS_HLS.
    """
    lista = os.environ.get("AULA_VIDEOS_LISTA")
    if lista:
        try:
            return [(v["archivo"], float(v["mb"])) for v in json.loads(Path(lista).read_text(encoding="utf-8"))]
        except (OSError, ValueError, KeyError):
            return []
    if not VIDEOS_DIR.is_dir():
        return []
    return [(a.name, a.stat().st_size / (1024 * 1024)) for a in VIDEOS_DIR.iterdir()
            if a.is_file() and a.suffix.lower() in EXTENSIONES_VIDEO]


def listar_videos() -> list[dict]:
    """Videos de la carpeta, ordenados por semana, con los temas que explican."""
    archivos = _archivos_video()
    if not archivos:
        return []
    hls = os.environ.get("AULA_VIDEOS_HLS", "")
    temas = q(
        "SELECT t.id, t.titulo, t.fuente, t.unidad_id, u.numero AS u_numero, u.titulo AS u_titulo "
        "FROM temas t JOIN unidades u ON u.id = t.unidad_id ORDER BY u.numero, t.orden, t.id"
    )
    por_fuente: dict[str, list] = {}
    for t in temas:
        por_fuente.setdefault(t["fuente"].strip().upper(), []).append(t)
    videos = []
    for nombre, mb in archivos:
        archivo = Path(nombre)
        if archivo.suffix.lower() not in EXTENSIONES_VIDEO:
            continue
        semanas = sorted({int(n) for n in re.findall(r"\d+", archivo.stem)})
        temas_video = [t for s in semanas for t in por_fuente.get(f"S{s}", [])]
        slug = _slug(archivo.stem)
        videos.append({
            "slug": slug,
            "archivo": archivo.name,
            "tipo": EXTENSIONES_VIDEO[archivo.suffix.lower()],
            "titulo": _titulo_video(semanas, archivo.stem),
            "semanas": semanas,
            "temas": temas_video,
            "unidad": temas_video[0] if temas_video else None,
            "mb": mb,
            "hls": f"{hls}{slug}/index.m3u8" if hls else "",
        })
    videos.sort(key=lambda v: (v["semanas"][:1] or [999], v["titulo"]))
    return videos


def _video_o_404(slug: str) -> tuple[dict, list[dict]]:
    videos = listar_videos()
    for v in videos:
        if v["slug"] == slug:
            return v, videos
    abort(404, "No existe ese video.")


def _vistos_video() -> set[str]:
    filas = q("SELECT video FROM videos_vistos WHERE user_id = ?", (g.user["id"],))
    return {f["video"] for f in filas}


@app.route("/videos")
@login_required
def videos():
    lista = listar_videos()
    vistos = _vistos_video()
    grupos: list[tuple] = []  # (número de unidad, título, [videos])
    for v in lista:
        clave = (v["unidad"]["u_numero"], v["unidad"]["u_titulo"]) if v["unidad"] else (None, "Otras clases")
        if grupos and grupos[-1][:2] == clave:
            grupos[-1][2].append(v)
        else:
            grupos.append((*clave, [v]))
    return render_template("videos.html", grupos=grupos, total=len(lista),
                           n_vistos=sum(v["slug"] in vistos for v in lista),
                           vistos=vistos, active_section="videos")


@app.route("/videos/<slug>")
@login_required
def video(slug: str):
    v, lista = _video_o_404(slug)
    if g.user["rol"] == "alumno":
        run("INSERT OR IGNORE INTO videos_vistos (user_id, video, creado) VALUES (?,?,?)",
            (g.user["id"], v["slug"], ahora()))
    pos = lista.index(v)
    anterior = lista[pos - 1] if pos > 0 else None
    siguiente = lista[pos + 1] if pos < len(lista) - 1 else None
    return render_template("video.html", v=v, anterior=anterior, siguiente=siguiente,
                           active_section="videos")


@app.route("/videos/<slug>/archivo")
@login_required
def video_archivo(slug: str):
    v, _ = _video_o_404(slug)
    # conditional=True responde a las peticiones por rangos: el reproductor puede
    # adelantar sin descargar el archivo entero.
    return send_from_directory(VIDEOS_DIR, v["archivo"], mimetype=v["tipo"], conditional=True, max_age=3600)


# ---------------------------------------------------------------- preguntas: mostrar y calificar


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip().lower()


def permutacion(semilla: int, pregunta_id: int, n: int) -> list[int]:
    """Orden en que se muestran las opciones: determinista, para poder recalcularlo al calificar."""
    indices = list(range(n))
    random.Random(semilla * 7919 + pregunta_id * 31 + n).shuffle(indices)
    if n > 1 and indices == list(range(n)):
        indices.reverse()
    return indices


def preparar_preguntas(filas, semilla: int | None = None) -> list[dict]:
    """Convierte las filas de la base en preguntas listas para mostrar.

    En el simulador (`semilla`) se baraja también el orden de las opciones, para que
    el mismo test no se pueda memorizar por la posición de la respuesta. En las
    actividades de cada tema las opciones conservan el orden que escribió el docente.
    Los elementos de las preguntas de ordenar siempre se mezclan: si no, se vería
    la respuesta.
    """
    preguntas = []
    for f in filas:
        p = dict(f)
        p["opciones"] = json.loads(f["opciones"] or "[]")
        p["respuesta"] = json.loads(f["respuesta"]) if f["respuesta"] else None
        n = len(p["opciones"])
        barajar = n and (p["tipo"] == "ordenar" or (p["tipo"] == "opcion" and semilla is not None))
        if barajar:
            p["perm"] = permutacion(semilla if semilla is not None else 0, p["id"], n)
            p["mostrar"] = [p["opciones"][i] for i in p["perm"]]
        else:
            p["perm"] = list(range(n))
            p["mostrar"] = list(p["opciones"])
        preguntas.append(p)
    return preguntas


def calificar(preguntas: list[dict], form) -> tuple[list[dict], float, float]:
    detalle, total, maximo = [], 0.0, 0.0
    for p in preguntas:
        pts = float(p["puntos"])
        maximo += pts
        campo = f"q{p['id']}"
        opciones, resp, perm = p["opciones"], p["respuesta"], p["perm"]
        fraccion = 0.0
        if p["tipo"] == "opcion":
            try:
                mostrado = int(form.get(campo, ""))
            except ValueError:
                mostrado = None
            real = perm[mostrado] if mostrado is not None and 0 <= mostrado < len(perm) else None
            dada = opciones[real] if real is not None else "(sin respuesta)"
            correcta = opciones[resp]
            fraccion = 1.0 if real == resp else 0.0
        elif p["tipo"] == "vf":
            crudo = form.get(campo, "")
            dada = {"verdadero": "Verdadero", "falso": "Falso"}.get(crudo, "(sin respuesta)")
            correcta = "Verdadero" if resp else "Falso"
            fraccion = 1.0 if crudo == ("verdadero" if resp else "falso") else 0.0
        elif p["tipo"] == "completar":
            crudo = form.get(campo, "").strip()[:200]
            dada = crudo or "(sin respuesta)"
            correcta = " / ".join(resp)
            fraccion = 1.0 if crudo and normalizar(crudo) in {normalizar(x) for x in resp} else 0.0
        else:  # ordenar
            n = len(opciones)
            posiciones = []
            for d in range(n):
                try:
                    posiciones.append(int(form.get(f"{campo}_{d}", "")))
                except ValueError:
                    posiciones.append(0)
            correcta = " → ".join(opciones)
            if sorted(posiciones) == list(range(1, n + 1)):
                aciertos = sum(1 for d, pos in enumerate(posiciones) if pos == perm[d] + 1)
                ordenados = sorted(range(n), key=lambda d: posiciones[d])
                dada = " → ".join(opciones[perm[d]] for d in ordenados)
                fraccion = aciertos / n
            else:
                dada = "(orden incompleto o con posiciones repetidas)"
        ganados = round(pts * fraccion, 4)
        total += ganados
        detalle.append({
            "enunciado": p["enunciado"], "tipo": p["tipo"], "dada": dada, "correcta": correcta,
            "estado": "correcta" if fraccion == 1.0 else ("parcial" if fraccion > 0 else "incorrecta"),
            "puntos": pts, "ganados": ganados, "explicacion": p["explicacion"],
        })
    return detalle, total, maximo


# ---------------------------------------------------------------- actividades de cada tema


@app.route("/actividad/<int:actividad_id>", methods=["GET", "POST"])
@login_required
def actividad(actividad_id: int):
    a = q(
        """SELECT a.*, t.titulo AS t_titulo, t.unidad_id AS unidad_id FROM actividades a
           JOIN temas t ON t.id = a.tema_id WHERE a.id = ?""",
        (actividad_id,), one=True,
    ) or abort(404, "No existe esa actividad.")
    preguntas = preparar_preguntas(
        q("SELECT * FROM preguntas WHERE actividad_id = ? ORDER BY orden, id", (actividad_id,))
    )
    if not preguntas:
        abort(404, "Esta actividad todavía no tiene preguntas.")
    if request.method == "POST":
        detalle, puntaje, maximo = calificar(preguntas, request.form)
        if g.user["rol"] in STAFF:
            return render_template(
                "resultado.html", titulo=a["titulo"], volver=url_for("tema", tema_id=a["tema_id"]),
                reintentar=url_for("actividad", actividad_id=a["id"]), detalle=detalle, puntaje=puntaje,
                maximo=maximo, vista_previa=True, active_unit=a["unidad_id"], active_tema=a["tema_id"],
            )
        cur = run(
            "INSERT INTO intentos (user_id, actividad_id, puntaje, maximo, detalle, creado) VALUES (?,?,?,?,?,?)",
            (g.user["id"], actividad_id, puntaje, maximo, json.dumps(detalle, ensure_ascii=False), ahora()),
        )
        return redirect(url_for("intento", intento_id=cur.lastrowid))
    return render_template("actividad.html", a=a, preguntas=preguntas,
                           active_unit=a["unidad_id"], active_tema=a["tema_id"])


@app.route("/intento/<int:intento_id>")
@login_required
def intento(intento_id: int):
    i = q("SELECT * FROM intentos WHERE id = ?", (intento_id,), one=True) or abort(404, "No existe ese intento.")
    if g.user["rol"] not in STAFF and i["user_id"] != g.user["id"]:
        abort(403, "Solo puedes ver tus propios intentos.")
    a = q(
        "SELECT a.*, t.titulo AS t_titulo, t.unidad_id AS unidad_id FROM actividades a JOIN temas t ON t.id = a.tema_id WHERE a.id = ?",
        (i["actividad_id"],), one=True,
    )
    alumno = q("SELECT nombre, username FROM users WHERE id = ?", (i["user_id"],), one=True)
    return render_template(
        "resultado.html", titulo=a["titulo"], volver=url_for("tema", tema_id=a["tema_id"]),
        reintentar=url_for("actividad", actividad_id=a["id"]), detalle=json.loads(i["detalle"]),
        puntaje=i["puntaje"], maximo=i["maximo"], vista_previa=False, creado=i["creado"],
        alumno=alumno if g.user["rol"] in STAFF else None,
        active_unit=a["unidad_id"], active_tema=a["tema_id"],
    )


# ---------------------------------------------------------------- simulador


def cuantos_tests(total_banco: int) -> int:
    """Cuántos tests distintos salen del banco de una unidad."""
    return max(1, total_banco // PREGUNTAS_POR_TEST) if total_banco else 0


def orden_estable(unidad_id: int | None, origen: str = "curso") -> list[int]:
    """Todas las preguntas del banco en un orden fijo y con los tipos repartidos.

    Los tipos se intercalan según su posición relativa, así cada bloque de 15
    preguntas queda variado y los tests no se repiten entre sí. En el banco del
    examen se respeta el orden original de las preguntas.
    """
    if origen == "examen":
        return [f["id"] for f in q("SELECT id FROM examen ORDER BY numero, id")]
    if unidad_id is None:
        filas = q("SELECT id, tipo FROM banco ORDER BY id")
    else:
        filas = q("SELECT id, tipo FROM banco WHERE unidad_id = ? ORDER BY id", (unidad_id,))
    por_tipo: dict[str, list[int]] = {}
    for f in filas:
        por_tipo.setdefault(f["tipo"], []).append(f["id"])
    rnd = random.Random(90210 + (unidad_id or 0))
    marcados = []
    for tipo, ids in sorted(por_tipo.items()):
        rnd.shuffle(ids)
        for i, pid in enumerate(ids):
            marcados.append(((i + 0.5) / len(ids), tipo, pid))
    marcados.sort()
    return [pid for _, _, pid in marcados]


def armar_test(unidad_id: int | None, numero: int | None, origen: str = "curso") -> list[int]:
    """Devuelve los ids de las preguntas del test pedido (numero None = aleatorio)."""
    orden = orden_estable(unidad_id, origen)
    if not orden:
        return []
    if numero is None:
        if len(orden) <= PREGUNTAS_POR_TEST:
            elegidas = list(orden)
            random.shuffle(elegidas)
            return elegidas
        return random.sample(orden, PREGUNTAS_POR_TEST)
    total = cuantos_tests(len(orden))
    numero = max(1, min(numero, total))
    inicio = (numero - 1) * PREGUNTAS_POR_TEST
    return orden[inicio:inicio + PREGUNTAS_POR_TEST] or orden[:PREGUNTAS_POR_TEST]


@app.route("/simulador")
@login_required
def simulador():
    unidades = q(
        """
        SELECT u.id, u.numero, u.titulo,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id) AS n_banco
        FROM unidades u ORDER BY u.numero, u.id
        """
    )
    mejores = {}
    for fila in q(
        """SELECT etiqueta, MAX(puntaje * 10.0 / maximo) AS mejor, COUNT(*) AS veces
           FROM sim_intentos WHERE user_id = ? AND maximo > 0 GROUP BY etiqueta""",
        (g.user["id"],),
    ):
        mejores[fila["etiqueta"]] = fila
    bloques = []
    for u in unidades:
        bloques.append({
            "unidad": u,
            "tests": [{"numero": n, "etiqueta": etiqueta_test(u["numero"], n),
                       "mejor": mejores.get(etiqueta_test(u["numero"], n))}
                      for n in range(1, cuantos_tests(u["n_banco"]) + 1)],
        })
    total_banco = q("SELECT COUNT(*) AS n FROM banco", one=True)["n"]
    recientes = q(
        "SELECT * FROM sim_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC LIMIT 5",
        (g.user["id"],),
    )
    abierta = q(
        "SELECT * FROM sim_sesiones WHERE user_id = ? AND cerrado IS NULL ORDER BY id DESC LIMIT 1",
        (g.user["id"],), one=True,
    )
    return render_template("simulador.html", bloques=bloques, total_banco=total_banco,
                           general=etiqueta_test(None, None), mejor_general=mejores.get(etiqueta_test(None, None)),
                           recientes=recientes, abierta=abierta, por_test=PREGUNTAS_POR_TEST,
                           active_section="simulador")


@app.route("/examen")
@login_required
def examen():
    total = q("SELECT COUNT(*) AS n FROM examen", one=True)["n"]
    mejores = {}
    for fila in q(
        """SELECT etiqueta, MAX(puntaje * 10.0 / maximo) AS mejor, COUNT(*) AS veces
           FROM sim_intentos WHERE user_id = ? AND maximo > 0 AND etiqueta LIKE 'Examen · %'
           GROUP BY etiqueta""",
        (g.user["id"],),
    ):
        mejores[fila["etiqueta"]] = fila
    tests = [{"numero": n, "mejor": mejores.get(etiqueta_test(None, n, "examen"))}
             for n in range(1, cuantos_tests(total) + 1)]
    recientes = q(
        """SELECT * FROM sim_intentos WHERE user_id = ? AND etiqueta LIKE 'Examen · %'
           ORDER BY creado DESC, id DESC LIMIT 5""",
        (g.user["id"],),
    )
    abierta = q(
        "SELECT * FROM sim_sesiones WHERE user_id = ? AND origen = 'examen' AND cerrado IS NULL ORDER BY id DESC LIMIT 1",
        (g.user["id"],), one=True,
    )
    con_codigo = q("SELECT COUNT(*) AS n FROM examen WHERE contexto <> ''", one=True)["n"]
    completo = {
        "n": q("SELECT COUNT(*) AS n FROM examen WHERE numero BETWEEN 1 AND ?", (PDF_EXAMEN_HASTA,), one=True)["n"],
        "mejor": mejores.get(ETIQUETA_COMPLETO),
        "por_intento": PREGUNTAS_CUESTIONARIO,
    }
    return render_template("examen.html", total=total, tests=tests, recientes=recientes, abierta=abierta,
                           completo=completo,
                           con_codigo=con_codigo, por_test=PREGUNTAS_POR_TEST, active_section="examen")


# Las preguntas 1 a 134 del banco del examen son las del PDF «preguntas ABD», en el mismo orden.
PDF_EXAMEN_HASTA = 134
PREGUNTAS_CUESTIONARIO = 10
ETIQUETA_COMPLETO = "Examen · Cuestionario"


def etiqueta_test(unidad_numero: int | None, numero: int | None, origen: str = "curso") -> str:
    if origen == "examen":
        return "Examen · Test aleatorio" if numero is None else f"Examen · Test {numero}"
    if unidad_numero is None:
        return "Examen general"
    if numero is None:
        return f"Unidad {unidad_numero} · Test aleatorio"
    return f"Unidad {unidad_numero} · Test {numero}"


@app.route("/simulador/iniciar", methods=["POST"])
@login_required
def simulador_iniciar():
    origen = "examen" if request.form.get("origen") == "examen" else "curso"
    unidad_id = request.form.get("unidad_id", type=int) if origen == "curso" else None
    numero = request.form.get("numero", type=int)
    unidad_numero = None
    if unidad_id:
        fila = q("SELECT numero FROM unidades WHERE id = ?", (unidad_id,), one=True) or abort(404, "No existe esa unidad.")
        unidad_numero = fila["numero"]
    if origen == "examen" and request.form.get("completo"):
        # Cuestionario de 10 preguntas al azar entre las del PDF del examen. Se evitan las del
        # intento anterior para que cada intento traiga preguntas distintas.
        todas = [f["id"] for f in q("SELECT id FROM examen WHERE numero BETWEEN 1 AND ?", (PDF_EXAMEN_HASTA,))]
        previa = q("SELECT ids FROM sim_sesiones WHERE user_id = ? AND etiqueta = ? ORDER BY id DESC LIMIT 1",
                   (g.user["id"], ETIQUETA_COMPLETO), one=True)
        usadas = set(json.loads(previa["ids"])) if previa else set()
        nuevas = [i for i in todas if i not in usadas]
        if len(nuevas) < PREGUNTAS_CUESTIONARIO:
            nuevas = todas
        ids = random.sample(nuevas, min(PREGUNTAS_CUESTIONARIO, len(nuevas)))
        if len(ids) < 2:
            flash("Todavía no hay suficientes preguntas en ese banco.", "error")
            return redirect(url_for("examen"))
        cur = run(
            "INSERT INTO sim_sesiones (user_id, origen, unidad_id, etiqueta, ids, semilla, creado) VALUES (?,?,?,?,?,?,?)",
            (g.user["id"], "examen", None, ETIQUETA_COMPLETO, json.dumps(ids), secrets.randbelow(10 ** 6) + 1, ahora()),
        )
        return redirect(url_for("simulador_test", sesion_id=cur.lastrowid))
    ids = armar_test(unidad_id, numero, origen)
    if len(ids) < 2:
        flash("Todavía no hay suficientes preguntas en ese banco.", "error")
        return redirect(url_for("examen") if origen == "examen" else url_for("simulador"))
    cur = run(
        "INSERT INTO sim_sesiones (user_id, origen, unidad_id, etiqueta, ids, semilla, creado) VALUES (?,?,?,?,?,?,?)",
        (g.user["id"], origen, unidad_id, etiqueta_test(unidad_numero, numero, origen),
         json.dumps(ids), secrets.randbelow(10 ** 6) + 1, ahora()),
    )
    return redirect(url_for("simulador_test", sesion_id=cur.lastrowid))


def cargar_sesion(sesion_id: int):
    s = q("SELECT * FROM sim_sesiones WHERE id = ?", (sesion_id,), one=True) or abort(404, "No existe ese test.")
    if s["user_id"] != g.user["id"]:
        abort(403, "Ese test es de otra persona.")
    ids = json.loads(s["ids"])
    marcas = ",".join("?" * len(ids))
    tabla = "examen" if s["origen"] == "examen" else "banco"
    filas = q(f"SELECT * FROM {tabla} WHERE id IN ({marcas})", tuple(ids))
    por_id = {f["id"]: f for f in filas}
    ordenadas = [por_id[i] for i in ids if i in por_id]
    return s, preparar_preguntas(ordenadas, semilla=s["semilla"])


@app.route("/simulador/test/<int:sesion_id>", methods=["GET", "POST"])
@login_required
def simulador_test(sesion_id: int):
    s, preguntas = cargar_sesion(sesion_id)
    if s["cerrado"]:
        hecho = q("SELECT id FROM sim_intentos WHERE sesion_id = ? ORDER BY id DESC LIMIT 1", (sesion_id,), one=True)
        if hecho:
            return redirect(url_for("simulador_resultado", intento_id=hecho["id"]))
        abort(404, "Ese test ya se cerró.")
    if not preguntas:
        abort(404, "Las preguntas de este test ya no están disponibles.")
    if request.method == "POST":
        detalle, puntaje, maximo = calificar(preguntas, request.form)
        try:
            segundos = int((datetime.now(timezone.utc) - _a_utc(s["creado"])).total_seconds())
        except ValueError:
            segundos = None
        segundos = max(0, min(segundos, 86400)) if segundos is not None else None
        conexion = get_db()
        cur = conexion.execute(
            """INSERT INTO sim_intentos (sesion_id, user_id, unidad_id, etiqueta, puntaje, maximo, segundos, detalle, creado)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (sesion_id, g.user["id"], s["unidad_id"], s["etiqueta"], puntaje, maximo, segundos,
             json.dumps(detalle, ensure_ascii=False), ahora()),
        )
        conexion.execute("UPDATE sim_sesiones SET cerrado = ? WHERE id = ?", (ahora(), sesion_id))
        conexion.commit()
        return redirect(url_for("simulador_resultado", intento_id=cur.lastrowid))
    return render_template("simulador_test.html", s=s, preguntas=preguntas,
                           active_section="examen" if s["origen"] == "examen" else "simulador",
                           active_unit=s["unidad_id"])


@app.route("/simulador/resultado/<int:intento_id>")
@login_required
def simulador_resultado(intento_id: int):
    i = q("SELECT * FROM sim_intentos WHERE id = ?", (intento_id,), one=True) or abort(404, "No existe ese resultado.")
    if g.user["rol"] not in STAFF and i["user_id"] != g.user["id"]:
        abort(403, "Solo puedes ver tus propios resultados.")
    alumno = q("SELECT nombre, username FROM users WHERE id = ?", (i["user_id"],), one=True)
    del_examen = i["etiqueta"].startswith("Examen ·")
    return render_template(
        "resultado.html", titulo=i["etiqueta"], volver=url_for("examen") if del_examen else url_for("simulador"),
        reintentar=None, detalle=json.loads(i["detalle"]), puntaje=i["puntaje"], maximo=i["maximo"],
        vista_previa=False, creado=i["creado"], segundos=i["segundos"],
        alumno=alumno if g.user["rol"] in STAFF else None,
        active_section="examen" if del_examen else "simulador", active_unit=i["unidad_id"],
    )


# ---------------------------------------------------------------- simulador de ejercicios (código T-SQL)

MAX_CODIGO = 20000


def _test_o_404(numero: int) -> dict:
    return EJ.TESTS.get(numero) or abort(404, "No existe ese test.")


@app.route("/ejercicios")
@login_required
def ejercicios():
    mejores = {f["test"]: f for f in q(
        """SELECT test, MAX(puntaje * 10.0 / maximo) AS mejor, COUNT(*) AS veces
           FROM ej_intentos WHERE user_id = ? AND maximo > 0 GROUP BY test""", (g.user["id"],))}
    tests = [{"numero": n, "nombre": t["nombre"], "titulo": t["titulo"], "tema": t["tema"], "n_variantes": len(t["variantes"]),
              "mejor": mejores.get(n)} for n, t in EJ.TESTS.items()]
    recientes = q("SELECT * FROM ej_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC LIMIT 8",
                  (g.user["id"],))
    return render_template("ejercicios.html", tests=tests, recientes=recientes, active_section="ejercicios")


@app.route("/ejercicios/<int:numero>/nuevo", methods=["POST"])
@login_required
def ejercicio_nuevo(numero: int):
    test = _test_o_404(numero)
    ultima = session.get(f"ej_ultima_{numero}")
    opciones = [v for v in test["variantes"] if v["clave"] != ultima] or test["variantes"]
    v = random.choice(opciones)
    session[f"ej_ultima_{numero}"] = v["clave"]
    session[f"ej_inicio_{numero}"] = ahora()
    return redirect(url_for("ejercicio", numero=numero, clave=v["clave"]))


@app.route("/ejercicios/<int:numero>/<clave>", methods=["GET", "POST"])
@login_required
def ejercicio(numero: int, clave: str):
    test = _test_o_404(numero)
    v = EJ.variante(numero, clave) or abort(404, "No existe ese ejercicio.")
    codigo = ""
    if request.method == "POST":
        codigo = (request.form.get("codigo") or "")[:MAX_CODIGO]
        if not codigo.strip():
            flash("Escribe tu código antes de calificar.", "error")
        else:
            criterios, puntaje, maximo = EJ.calificar(numero, v, codigo)
            segundos = None
            inicio = session.pop(f"ej_inicio_{numero}", None)
            if inicio:
                try:
                    segundos = int((datetime.now(timezone.utc) - _a_utc(inicio)).total_seconds())
                    segundos = max(0, min(segundos, 86400))
                except ValueError:
                    segundos = None
            cur = run(
                """INSERT INTO ej_intentos (user_id, test, variante, codigo, puntaje, maximo, detalle, segundos, creado)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (g.user["id"], numero, clave, codigo, puntaje, maximo,
                 json.dumps(criterios, ensure_ascii=False), segundos, ahora()),
            )
            return redirect(url_for("ejercicio_resultado", intento_id=cur.lastrowid))
    else:
        session.setdefault(f"ej_inicio_{numero}", ahora())
    return render_template("ejercicio.html", numero=numero, test=test, v=v, codigo=codigo,
                           enunciado=EJ.enunciado(numero, v), esquema=EJ.ESQUEMAS[v["esquema"]],
                           diagrama=EJ.diagrama(v["esquema"]), active_section="ejercicios")


@app.route("/ejercicios/resultado/<int:intento_id>")
@login_required
def ejercicio_resultado(intento_id: int):
    i = q("SELECT * FROM ej_intentos WHERE id = ?", (intento_id,), one=True) or abort(404, "No existe ese resultado.")
    if g.user["rol"] not in STAFF and i["user_id"] != g.user["id"]:
        abort(403, "Solo puedes ver tus propios resultados.")
    test = _test_o_404(i["test"])
    v = EJ.variante(i["test"], i["variante"])
    alumno = q("SELECT nombre, username FROM users WHERE id = ?", (i["user_id"],), one=True)
    return render_template(
        "ejercicio_resultado.html", i=i, test=test, v=v, criterios=json.loads(i["detalle"]),
        enunciado=EJ.enunciado(i["test"], v) if v else "", solucion=EJ.solucion(i["test"], v) if v else "",
        esquema=EJ.ESQUEMAS[v["esquema"]] if v else None,
        alumno=alumno if g.user["rol"] in STAFF and i["user_id"] != g.user["id"] else None,
        active_section="ejercicios",
    )


# ---------------------------------------------------------------- notas del alumno


@app.route("/mis-notas")
@login_required
def mis_notas():
    filas = q(
        """
        SELECT i.id, i.puntaje, i.maximo, i.creado, a.titulo AS actividad,
               t.titulo AS tema, u.numero AS unidad
        FROM intentos i JOIN actividades a ON a.id = i.actividad_id
        JOIN temas t ON t.id = a.tema_id JOIN unidades u ON u.id = t.unidad_id
        WHERE i.user_id = ? ORDER BY i.creado DESC, i.id DESC
        """,
        (g.user["id"],),
    )
    sim = q("SELECT * FROM sim_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC", (g.user["id"],))
    ej = q("SELECT * FROM ej_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC", (g.user["id"],))
    return render_template("mis_notas.html", intentos=filas, sim=sim, ej=ej, alumno=g.user, propio=True,
                           active_section="mis_notas")


# ---------------------------------------------------------------- panel de administración


@app.route("/admin")
@staff_required
def panel():
    cifras = {
        "alumnos": q("SELECT COUNT(*) AS n FROM users WHERE rol = 'alumno'", one=True)["n"],
        "temas": q("SELECT COUNT(*) AS n FROM temas", one=True)["n"],
        "actividades": q("SELECT COUNT(*) AS n FROM actividades", one=True)["n"],
        "banco": q("SELECT COUNT(*) AS n FROM banco", one=True)["n"],
        "examen": q("SELECT COUNT(*) AS n FROM examen", one=True)["n"],
        "intentos": q("SELECT COUNT(*) AS n FROM intentos", one=True)["n"],
        "sim": q("SELECT COUNT(*) AS n FROM sim_intentos", one=True)["n"],
    }
    recientes = q(
        """
        SELECT i.id AS id, u.nombre AS nombre, a.titulo AS que, i.puntaje AS puntaje,
               i.maximo AS maximo, i.creado AS creado, 'actividad' AS clase
        FROM intentos i JOIN users u ON u.id = i.user_id JOIN actividades a ON a.id = i.actividad_id
        UNION ALL
        SELECT s.id, u.nombre, s.etiqueta, s.puntaje, s.maximo, s.creado, 'simulador'
        FROM sim_intentos s JOIN users u ON u.id = s.user_id
        ORDER BY creado DESC, id DESC LIMIT 10
        """
    )
    return render_template("docente/panel.html", cifras=cifras, recientes=recientes, active_section="docente")


# ---- unidades


@app.route("/admin/unidad/nueva", methods=["GET", "POST"])
@app.route("/admin/unidad/<int:unidad_id>/editar", methods=["GET", "POST"])
@staff_required
def unidad_form(unidad_id: int | None = None):
    u = None
    if unidad_id:
        u = q("SELECT * FROM unidades WHERE id = ?", (unidad_id,), one=True) or abort(404, "No existe esa unidad.")
    siguiente = q("SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM unidades", one=True)["n"]
    datos = {
        "numero": u["numero"] if u else siguiente,
        "titulo": u["titulo"] if u else "",
        "descripcion": u["descripcion"] if u else "",
    }
    if request.method == "POST":
        datos["titulo"] = request.form.get("titulo", "").strip()
        datos["descripcion"] = request.form.get("descripcion", "").strip()
        errores = []
        try:
            datos["numero"] = int(request.form.get("numero", ""))
            if not 1 <= datos["numero"] <= 99:
                raise ValueError
        except ValueError:
            errores.append("El número de unidad debe estar entre 1 y 99.")
        if not datos["titulo"] or len(datos["titulo"]) > 150:
            errores.append("Escribe un título de hasta 150 caracteres.")
        if len(datos["descripcion"]) > 500:
            errores.append("La descripción admite hasta 500 caracteres.")
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            if u:
                run("UPDATE unidades SET numero=?, titulo=?, descripcion=? WHERE id=?",
                    (datos["numero"], datos["titulo"], datos["descripcion"], unidad_id))
                destino = unidad_id
            else:
                destino = run("INSERT INTO unidades (numero, titulo, descripcion) VALUES (?,?,?)",
                              (datos["numero"], datos["titulo"], datos["descripcion"])).lastrowid
            flash("Unidad guardada.", "ok")
            return redirect(url_for("unidad", unidad_id=destino))
    return render_template("docente/unidad_form.html", u=u, datos=datos, active_section="docente")


@app.route("/admin/unidad/<int:unidad_id>/eliminar", methods=["POST"])
@admin_required
def unidad_eliminar(unidad_id: int):
    run("DELETE FROM unidades WHERE id = ?", (unidad_id,))
    flash("Unidad eliminada junto con sus temas, actividades y preguntas del banco.", "ok")
    return redirect(url_for("inicio"))


# ---- temas


def interpretar_repasos(texto: str) -> tuple[list[tuple[str, str]], list[str]]:
    repasos, errores = [], []
    for n, linea in enumerate(texto.splitlines(), 1):
        if not linea.strip():
            continue
        if "||" not in linea:
            errores.append(f"Línea {n} de las preguntas de repaso: separa la pregunta y la respuesta con ||.")
            continue
        pregunta, respuesta = (x.strip() for x in linea.split("||", 1))
        if not pregunta or not respuesta:
            errores.append(f"Línea {n} de las preguntas de repaso: falta la pregunta o la respuesta.")
            continue
        repasos.append((pregunta[:300], respuesta[:1000]))
    return repasos, errores


@app.route("/admin/tema/nuevo", methods=["GET", "POST"])
@app.route("/admin/tema/<int:tema_id>/editar", methods=["GET", "POST"])
@staff_required
def tema_form(tema_id: int | None = None):
    t = None
    if tema_id:
        t = q("SELECT * FROM temas WHERE id = ?", (tema_id,), one=True) or abort(404, "No existe ese tema.")
    unidades = q("SELECT id, numero, titulo FROM unidades ORDER BY numero, id")
    if not unidades:
        flash("Primero crea una unidad.", "error")
        return redirect(url_for("unidad_form"))
    pedida = request.args.get("unidad", type=int)
    unidad_defecto = t["unidad_id"] if t else (pedida if any(u["id"] == pedida for u in unidades) else unidades[0]["id"])
    repasos_texto = ""
    if t:
        repasos_texto = "\n".join(
            f"{r['pregunta']} || {r['respuesta']}"
            for r in q("SELECT * FROM repasos WHERE tema_id=? ORDER BY orden, id", (tema_id,))
        )
    siguiente_orden = q("SELECT COALESCE(MAX(orden), 0) + 1 AS n FROM temas WHERE unidad_id = ?",
                        (unidad_defecto,), one=True)["n"]
    datos = {
        "unidad_id": unidad_defecto,
        "orden": t["orden"] if t else siguiente_orden,
        "titulo": t["titulo"] if t else "",
        "objetivo": t["objetivo"] if t else "",
        "contenido": t["contenido"] if t else "",
        "repasos": repasos_texto,
    }
    if request.method == "POST":
        errores = []
        datos["titulo"] = request.form.get("titulo", "").strip()
        datos["objetivo"] = request.form.get("objetivo", "").strip()
        datos["contenido"] = request.form.get("contenido", "").replace("\r\n", "\n").strip()
        datos["repasos"] = request.form.get("repasos", "")
        try:
            datos["unidad_id"] = int(request.form.get("unidad_id", ""))
            if not any(u["id"] == datos["unidad_id"] for u in unidades):
                raise ValueError
        except ValueError:
            errores.append("Elige una unidad válida.")
        try:
            datos["orden"] = int(request.form.get("orden", ""))
            if not 1 <= datos["orden"] <= 999:
                raise ValueError
        except ValueError:
            errores.append("El orden debe ser un número entre 1 y 999.")
        if not datos["titulo"] or len(datos["titulo"]) > 150:
            errores.append("Escribe un título de hasta 150 caracteres.")
        if len(datos["objetivo"]) > 1000:
            errores.append("El objetivo admite hasta 1000 caracteres.")
        if len(datos["contenido"]) > 60000:
            errores.append("El contenido es demasiado largo (máximo 60 000 caracteres).")
        repasos, errores_repasos = interpretar_repasos(datos["repasos"])
        errores += errores_repasos
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            conexion = get_db()
            if t:
                conexion.execute(
                    "UPDATE temas SET unidad_id=?, orden=?, titulo=?, objetivo=?, contenido=? WHERE id=?",
                    (datos["unidad_id"], datos["orden"], datos["titulo"], datos["objetivo"], datos["contenido"], tema_id),
                )
                destino = tema_id
            else:
                destino = conexion.execute(
                    "INSERT INTO temas (unidad_id, orden, titulo, objetivo, contenido) VALUES (?,?,?,?,?)",
                    (datos["unidad_id"], datos["orden"], datos["titulo"], datos["objetivo"], datos["contenido"]),
                ).lastrowid
            conexion.execute("DELETE FROM repasos WHERE tema_id = ?", (destino,))
            for n, (p, r) in enumerate(repasos, 1):
                conexion.execute("INSERT INTO repasos (tema_id, orden, pregunta, respuesta) VALUES (?,?,?,?)",
                                 (destino, n, p, r))
            conexion.commit()
            flash("Tema guardado.", "ok")
            return redirect(url_for("tema", tema_id=destino))
    return render_template(
        "docente/tema_form.html", t=t, datos=datos, unidades=unidades,
        active_unit=datos["unidad_id"], active_tema=tema_id, active_section="docente",
    )


@app.route("/admin/tema/<int:tema_id>/eliminar", methods=["POST"])
@staff_required
def tema_eliminar(tema_id: int):
    t = q("SELECT unidad_id FROM temas WHERE id = ?", (tema_id,), one=True) or abort(404, "No existe ese tema.")
    run("DELETE FROM temas WHERE id = ?", (tema_id,))
    flash("Tema eliminado junto con sus actividades.", "ok")
    return redirect(url_for("unidad", unidad_id=t["unidad_id"]))


# ---- validación de preguntas (actividades y banco)

TIPOS = {"opcion", "vf", "completar", "ordenar"}


def _texto(valor, maximo: int) -> str:
    return str(valor if valor is not None else "").strip()[:maximo]


def validar_preguntas(crudas, maximo_preguntas: int = 50) -> tuple[list[dict], list[str]]:
    errores: list[str] = []
    if not isinstance(crudas, list) or not crudas:
        return [], ["Agrega al menos una pregunta."]
    if len(crudas) > maximo_preguntas:
        errores.append(f"Se pueden guardar hasta {maximo_preguntas} preguntas a la vez.")
        crudas = crudas[:maximo_preguntas]
    limpias = []
    for n, p in enumerate(crudas, 1):
        etiqueta = f"Pregunta {n}"
        if not isinstance(p, dict) or p.get("tipo") not in TIPOS:
            errores.append(f"{etiqueta}: elige un tipo de pregunta.")
            continue
        tipo = p["tipo"]
        enunciado = _texto(p.get("enunciado"), 1500)
        if not enunciado:
            errores.append(f"{etiqueta}: escribe el enunciado.")
        try:
            puntos = float(p.get("puntos", 1))
            if not 0.25 <= puntos <= 20:
                raise ValueError
        except (TypeError, ValueError):
            errores.append(f"{etiqueta}: los puntos deben estar entre 0.25 y 20.")
            puntos = 1.0
        explicacion = _texto(p.get("explicacion"), 1000)
        contexto = str(p.get("contexto") or "").replace("\r\n", "\n").strip()[:8000]
        opciones: list[str] = []
        respuesta = None
        if tipo == "opcion":
            opciones = [_texto(o, 400) for o in (p.get("opciones") or []) if _texto(o, 400)]
            if not 2 <= len(opciones) <= 6:
                errores.append(f"{etiqueta}: escribe entre 2 y 6 opciones.")
            try:
                respuesta = int(p.get("respuesta"))
                if not 0 <= respuesta < len(opciones):
                    raise ValueError
            except (TypeError, ValueError):
                errores.append(f"{etiqueta}: marca cuál es la opción correcta.")
        elif tipo == "vf":
            if not isinstance(p.get("respuesta"), bool):
                errores.append(f"{etiqueta}: indica si la afirmación es verdadera o falsa.")
            respuesta = bool(p.get("respuesta"))
        elif tipo == "completar":
            respuesta = [_texto(x, 120) for x in (p.get("respuesta") or []) if _texto(x, 120)]
            if not respuesta:
                errores.append(f"{etiqueta}: escribe al menos una respuesta aceptada.")
        else:  # ordenar
            opciones = [_texto(o, 400) for o in (p.get("opciones") or []) if _texto(o, 400)]
            if not 2 <= len(opciones) <= 8:
                errores.append(f"{etiqueta}: escribe entre 2 y 8 elementos para ordenar.")
        limpias.append({
            "tipo": tipo, "contexto": contexto, "enunciado": enunciado, "opciones": opciones,
            "respuesta": respuesta, "explicacion": explicacion, "puntos": puntos,
        })
    return ([], errores) if errores else (limpias, [])


def validar_actividad(datos) -> tuple[dict | None, list[str]]:
    if not isinstance(datos, dict):
        return None, ["Los datos de la actividad no son válidos."]
    errores = []
    titulo = _texto(datos.get("titulo"), 200)
    if not titulo:
        errores.append("Escribe un título para la actividad.")
    elif len(titulo) > 120:
        errores.append("El título admite hasta 120 caracteres.")
    descripcion = _texto(datos.get("descripcion"), 500)
    limpias, errores_preguntas = validar_preguntas(datos.get("preguntas"))
    errores += errores_preguntas
    if errores:
        return None, errores
    return {"titulo": titulo, "descripcion": descripcion, "preguntas": limpias}, []


def leer_payload():
    try:
        return json.loads(request.form.get("payload", ""))
    except json.JSONDecodeError:
        return None


# ---- actividades


@app.route("/admin/actividad/nueva", methods=["GET", "POST"])
@app.route("/admin/actividad/<int:actividad_id>/editar", methods=["GET", "POST"])
@staff_required
def actividad_form(actividad_id: int | None = None):
    a = None
    if actividad_id:
        a = q("SELECT * FROM actividades WHERE id = ?", (actividad_id,), one=True) or abort(404, "No existe esa actividad.")
        tema_id = a["tema_id"]
    else:
        tema_id = request.args.get("tema", type=int)
    t = q("SELECT * FROM temas WHERE id = ?", (tema_id,), one=True) or abort(404, "Elige un tema para la actividad.")
    inicial = {"titulo": "", "descripcion": "", "preguntas": []}
    if a:
        inicial = {
            "titulo": a["titulo"], "descripcion": a["descripcion"],
            "preguntas": [
                {
                    "tipo": p["tipo"], "contexto": p["contexto"], "enunciado": p["enunciado"],
                    "opciones": json.loads(p["opciones"] or "[]"),
                    "respuesta": json.loads(p["respuesta"]) if p["respuesta"] else None,
                    "explicacion": p["explicacion"], "puntos": p["puntos"],
                }
                for p in q("SELECT * FROM preguntas WHERE actividad_id = ? ORDER BY orden, id", (actividad_id,))
            ],
        }
    if request.method == "POST":
        crudo = leer_payload()
        limpio, errores = validar_actividad(crudo)
        if errores:
            for e in errores:
                flash(e, "error")
            if isinstance(crudo, dict):
                inicial = crudo
        else:
            conexion = get_db()
            if a:
                conexion.execute("UPDATE actividades SET titulo=?, descripcion=? WHERE id=?",
                                 (limpio["titulo"], limpio["descripcion"], actividad_id))
                destino = actividad_id
            else:
                destino = conexion.execute(
                    "INSERT INTO actividades (tema_id, titulo, descripcion, creada_por, creada) VALUES (?,?,?,?,?)",
                    (tema_id, limpio["titulo"], limpio["descripcion"], g.user["id"], ahora()),
                ).lastrowid
            guardar_preguntas(conexion, destino, limpio["preguntas"])
            conexion.commit()
            flash("Actividad guardada.", "ok")
            return redirect(url_for("tema", tema_id=tema_id))
    n_intentos = q("SELECT COUNT(*) AS n FROM intentos WHERE actividad_id = ?",
                   (actividad_id,), one=True)["n"] if a else 0
    return render_template(
        "docente/actividad_form.html", a=a, t=t, inicial=inicial, n_intentos=n_intentos,
        active_unit=t["unidad_id"], active_tema=t["id"], active_section="docente",
    )


@app.route("/admin/actividad/<int:actividad_id>/eliminar", methods=["POST"])
@staff_required
def actividad_eliminar(actividad_id: int):
    a = q("SELECT tema_id FROM actividades WHERE id = ?", (actividad_id,), one=True) or abort(404, "No existe esa actividad.")
    run("DELETE FROM actividades WHERE id = ?", (actividad_id,))
    flash("Actividad eliminada junto con sus intentos.", "ok")
    return redirect(url_for("tema", tema_id=a["tema_id"]))


# ---- banco de preguntas del simulador


@app.route("/admin/banco")
@staff_required
def banco():
    unidades = q(
        """
        SELECT u.id, u.numero, u.titulo,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id) AS n_banco,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id AND b.tipo = 'opcion') AS n_opcion,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id AND b.tipo = 'vf') AS n_vf,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id AND b.tipo = 'completar') AS n_completar,
          (SELECT COUNT(*) FROM banco b WHERE b.unidad_id = u.id AND b.tipo = 'ordenar') AS n_ordenar
        FROM unidades u ORDER BY u.numero, u.id
        """
    )
    filas = [dict(u, n_tests=cuantos_tests(u["n_banco"])) for u in unidades]
    total_examen = q("SELECT COUNT(*) AS n FROM examen", one=True)["n"]
    return render_template("docente/banco.html", unidades=filas, total_examen=total_examen,
                           n_tests_examen=cuantos_tests(total_examen), por_test=PREGUNTAS_POR_TEST,
                           active_section="docente")


@app.route("/admin/banco/<int:unidad_id>", methods=["GET", "POST"])
@staff_required
def banco_unidad(unidad_id: int):
    u = q("SELECT * FROM unidades WHERE id = ?", (unidad_id,), one=True) or abort(404, "No existe esa unidad.")
    temas = q("SELECT id, orden, titulo FROM temas WHERE unidad_id = ? ORDER BY orden, id", (unidad_id,))
    if request.method == "POST":
        crudo = leer_payload()
        tema_id = request.form.get("tema_id", type=int)
        if tema_id and not any(t["id"] == tema_id for t in temas):
            tema_id = None
        limpias, errores = validar_preguntas(crudo if isinstance(crudo, list) else (crudo or {}).get("preguntas"))
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            conexion = get_db()
            for p in limpias:
                guardar_en_banco(conexion, unidad_id, tema_id, p, g.user["id"])
            conexion.commit()
            flash(f"Se agregaron {len(limpias)} preguntas al banco de la unidad {u['numero']}.", "ok")
            return redirect(url_for("banco_unidad", unidad_id=unidad_id))
    preguntas = q(
        """SELECT b.*, t.titulo AS tema FROM banco b LEFT JOIN temas t ON t.id = b.tema_id
           WHERE b.unidad_id = ? ORDER BY b.id""",
        (unidad_id,),
    )
    return render_template("docente/banco_unidad.html", u=u, temas=temas, preguntas=preguntas,
                           n_tests=cuantos_tests(len(preguntas)), por_test=PREGUNTAS_POR_TEST,
                           active_unit=unidad_id, active_section="docente")


@app.route("/admin/banco/pregunta/<int:pregunta_id>/editar", methods=["GET", "POST"])
@staff_required
def banco_pregunta(pregunta_id: int):
    p = q("SELECT * FROM banco WHERE id = ?", (pregunta_id,), one=True) or abort(404, "No existe esa pregunta.")
    u = q("SELECT * FROM unidades WHERE id = ?", (p["unidad_id"],), one=True)
    temas = q("SELECT id, orden, titulo FROM temas WHERE unidad_id = ? ORDER BY orden, id", (p["unidad_id"],))
    inicial = {"titulo": "pregunta", "descripcion": "", "preguntas": [{
        "tipo": p["tipo"], "contexto": p["contexto"], "enunciado": p["enunciado"],
        "opciones": json.loads(p["opciones"] or "[]"),
        "respuesta": json.loads(p["respuesta"]) if p["respuesta"] else None,
        "explicacion": p["explicacion"], "puntos": p["puntos"],
    }]}
    if request.method == "POST":
        crudo = leer_payload()
        tema_id = request.form.get("tema_id", type=int)
        if tema_id and not any(t["id"] == tema_id for t in temas):
            tema_id = None
        limpias, errores = validar_preguntas(crudo if isinstance(crudo, list) else (crudo or {}).get("preguntas"), 1)
        if errores:
            for e in errores:
                flash(e, "error")
            if isinstance(crudo, dict) and crudo.get("preguntas"):
                inicial = crudo
        else:
            nueva = limpias[0]
            run(
                """UPDATE banco SET tema_id=?, tipo=?, contexto=?, enunciado=?, opciones=?, respuesta=?,
                   explicacion=?, puntos=? WHERE id=?""",
                (tema_id, nueva["tipo"], nueva["contexto"], nueva["enunciado"],
                 json.dumps(nueva["opciones"], ensure_ascii=False),
                 json.dumps(nueva["respuesta"], ensure_ascii=False),
                 nueva["explicacion"], nueva["puntos"], pregunta_id),
            )
            flash("Pregunta actualizada.", "ok")
            return redirect(url_for("banco_unidad", unidad_id=p["unidad_id"]))
    return render_template("docente/banco_pregunta.html", p=p, u=u, temas=temas, inicial=inicial,
                           active_unit=p["unidad_id"], active_section="docente")


@app.route("/admin/banco/pregunta/<int:pregunta_id>/eliminar", methods=["POST"])
@staff_required
def banco_pregunta_eliminar(pregunta_id: int):
    p = q("SELECT unidad_id FROM banco WHERE id = ?", (pregunta_id,), one=True) or abort(404, "No existe esa pregunta.")
    run("DELETE FROM banco WHERE id = ?", (pregunta_id,))
    flash("Pregunta eliminada del banco.", "ok")
    return redirect(url_for("banco_unidad", unidad_id=p["unidad_id"]))


@app.route("/admin/examen", methods=["GET", "POST"])
@staff_required
def examen_banco():
    if request.method == "POST":
        crudo = leer_payload()
        limpias, errores = validar_preguntas(crudo if isinstance(crudo, list) else (crudo or {}).get("preguntas"))
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            conexion = get_db()
            siguiente = conexion.execute("SELECT COALESCE(MAX(numero), 0) AS n FROM examen").fetchone()["n"]
            for i, nueva in enumerate(limpias, 1):
                guardar_en_examen(conexion, siguiente + i, nueva, g.user["id"])
            conexion.commit()
            flash(f"Se agregaron {len(limpias)} preguntas al banco del examen.", "ok")
            return redirect(url_for("examen_banco"))
    preguntas = q("SELECT * FROM examen ORDER BY numero, id")
    return render_template("docente/examen_banco.html", preguntas=preguntas,
                           n_tests=cuantos_tests(len(preguntas)), por_test=PREGUNTAS_POR_TEST,
                           active_section="docente")


@app.route("/admin/examen/pregunta/<int:pregunta_id>/editar", methods=["GET", "POST"])
@staff_required
def examen_pregunta(pregunta_id: int):
    p = q("SELECT * FROM examen WHERE id = ?", (pregunta_id,), one=True) or abort(404, "No existe esa pregunta.")
    inicial = {"preguntas": [{
        "tipo": p["tipo"], "contexto": p["contexto"], "enunciado": p["enunciado"],
        "opciones": json.loads(p["opciones"] or "[]"),
        "respuesta": json.loads(p["respuesta"]) if p["respuesta"] else None,
        "explicacion": p["explicacion"], "puntos": p["puntos"],
    }]}
    if request.method == "POST":
        crudo = leer_payload()
        limpias, errores = validar_preguntas(crudo if isinstance(crudo, list) else (crudo or {}).get("preguntas"), 1)
        if errores:
            for e in errores:
                flash(e, "error")
            if isinstance(crudo, dict) and crudo.get("preguntas"):
                inicial = crudo
        else:
            nueva = limpias[0]
            run(
                """UPDATE examen SET tipo=?, contexto=?, enunciado=?, opciones=?, respuesta=?, explicacion=?, puntos=?
                   WHERE id=?""",
                (nueva["tipo"], nueva["contexto"], nueva["enunciado"],
                 json.dumps(nueva["opciones"], ensure_ascii=False),
                 json.dumps(nueva["respuesta"], ensure_ascii=False),
                 nueva["explicacion"], nueva["puntos"], pregunta_id),
            )
            flash("Pregunta actualizada.", "ok")
            return redirect(url_for("examen_banco"))
    return render_template("docente/examen_pregunta.html", p=p, inicial=inicial, active_section="docente")


@app.route("/admin/examen/pregunta/<int:pregunta_id>/eliminar", methods=["POST"])
@staff_required
def examen_pregunta_eliminar(pregunta_id: int):
    if not q("SELECT 1 FROM examen WHERE id = ?", (pregunta_id,), one=True):
        abort(404, "No existe esa pregunta.")
    run("DELETE FROM examen WHERE id = ?", (pregunta_id,))
    flash("Pregunta eliminada del banco del examen.", "ok")
    return redirect(url_for("examen_banco"))


# ---- notas


@app.route("/admin/notas")
@staff_required
def notas():
    alumnos = q("SELECT id, nombre, username FROM users WHERE rol = 'alumno' ORDER BY nombre COLLATE NOCASE")
    total_act = q("SELECT COUNT(*) AS n FROM actividades", one=True)["n"]
    acumulado: dict[int, list[float]] = {}
    ultimo: dict[int, str] = {}
    for f in q(
        """SELECT user_id, actividad_id, MAX(CASE WHEN maximo > 0 THEN puntaje * 10.0 / maximo ELSE 0 END) AS mejor,
                  MAX(creado) AS ultimo
           FROM intentos GROUP BY user_id, actividad_id"""
    ):
        acumulado.setdefault(f["user_id"], []).append(f["mejor"])
        ultimo[f["user_id"]] = max(ultimo.get(f["user_id"], ""), f["ultimo"])
    sim: dict[int, dict] = {}
    for f in q(
        """SELECT user_id, COUNT(*) AS veces,
                  AVG(CASE WHEN maximo > 0 THEN puntaje * 10.0 / maximo END) AS promedio,
                  MAX(CASE WHEN maximo > 0 THEN puntaje * 10.0 / maximo END) AS mejor, MAX(creado) AS ultimo
           FROM sim_intentos GROUP BY user_id"""
    ):
        sim[f["user_id"]] = f
        ultimo[f["user_id"]] = max(ultimo.get(f["user_id"], ""), f["ultimo"])
    filas = []
    for al in alumnos:
        notas_alumno = acumulado.get(al["id"], [])
        s = sim.get(al["id"])
        filas.append({
            "id": al["id"], "nombre": al["nombre"], "username": al["username"],
            "hechas": len(notas_alumno),
            "promedio": sum(notas_alumno) / len(notas_alumno) if notas_alumno else None,
            "sim_veces": s["veces"] if s else 0,
            "sim_promedio": s["promedio"] if s else None,
            "sim_mejor": s["mejor"] if s else None,
            "ultimo": ultimo.get(al["id"]),
        })
    por_actividad = q(
        """
        SELECT a.id, a.titulo, t.titulo AS tema, u.numero AS unidad,
               COUNT(DISTINCT i.user_id) AS alumnos, COUNT(i.id) AS intentos,
               AVG(CASE WHEN i.maximo > 0 THEN i.puntaje * 10.0 / i.maximo END) AS promedio
        FROM actividades a JOIN temas t ON t.id = a.tema_id JOIN unidades u ON u.id = t.unidad_id
        LEFT JOIN intentos i ON i.actividad_id = a.id
        GROUP BY a.id ORDER BY u.numero, t.orden, a.id
        """
    )
    por_test = q(
        """
        SELECT etiqueta, COUNT(DISTINCT user_id) AS alumnos, COUNT(*) AS intentos,
               AVG(CASE WHEN maximo > 0 THEN puntaje * 10.0 / maximo END) AS promedio,
               AVG(segundos) AS tiempo
        FROM sim_intentos GROUP BY etiqueta ORDER BY etiqueta
        """
    )
    return render_template("docente/notas.html", filas=filas, total_act=total_act,
                           por_actividad=por_actividad, por_test=por_test, active_section="docente")


@app.route("/admin/notas/alumno/<int:user_id>")
@staff_required
def notas_alumno(user_id: int):
    alumno = q("SELECT id, nombre, username FROM users WHERE id = ?", (user_id,), one=True) or abort(404, "No existe ese alumno.")
    filas = q(
        """
        SELECT i.id, i.puntaje, i.maximo, i.creado, a.titulo AS actividad,
               t.titulo AS tema, u.numero AS unidad
        FROM intentos i JOIN actividades a ON a.id = i.actividad_id
        JOIN temas t ON t.id = a.tema_id JOIN unidades u ON u.id = t.unidad_id
        WHERE i.user_id = ? ORDER BY i.creado DESC, i.id DESC
        """,
        (user_id,),
    )
    sim = q("SELECT * FROM sim_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC", (user_id,))
    ej = q("SELECT * FROM ej_intentos WHERE user_id = ? ORDER BY creado DESC, id DESC", (user_id,))
    return render_template("mis_notas.html", intentos=filas, sim=sim, ej=ej, alumno=alumno, propio=False,
                           active_section="docente")


@app.route("/admin/notas/actividad/<int:actividad_id>")
@staff_required
def notas_actividad(actividad_id: int):
    a = q(
        "SELECT a.*, t.titulo AS t_titulo FROM actividades a JOIN temas t ON t.id = a.tema_id WHERE a.id = ?",
        (actividad_id,), one=True,
    ) or abort(404, "No existe esa actividad.")
    filas = q(
        """
        SELECT u.id, u.nombre, u.username, COUNT(i.id) AS intentos,
               MAX(CASE WHEN i.maximo > 0 THEN i.puntaje * 10.0 / i.maximo ELSE 0 END) AS mejor,
               MAX(i.creado) AS ultimo
        FROM intentos i JOIN users u ON u.id = i.user_id
        WHERE i.actividad_id = ? GROUP BY u.id ORDER BY u.nombre COLLATE NOCASE
        """,
        (actividad_id,),
    )
    return render_template("docente/notas_actividad.html", a=a, filas=filas, active_section="docente")


def _celda_csv(valor):
    """Evita que Excel interprete como fórmula el texto que escribieron los alumnos."""
    if isinstance(valor, str) and valor[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + valor
    return valor


@app.route("/admin/notas.csv")
@staff_required
def notas_csv():
    filas = q(
        """
        SELECT us.nombre, us.username, 'Actividad' AS clase, un.numero AS unidad, a.titulo AS que,
               MAX(CASE WHEN i.maximo > 0 THEN i.puntaje * 10.0 / i.maximo ELSE 0 END) AS mejor,
               COUNT(*) AS intentos, MAX(i.creado) AS ultimo
        FROM intentos i JOIN users us ON us.id = i.user_id
        JOIN actividades a ON a.id = i.actividad_id JOIN temas t ON t.id = a.tema_id
        JOIN unidades un ON un.id = t.unidad_id
        GROUP BY i.user_id, i.actividad_id
        UNION ALL
        SELECT us.nombre, us.username, 'Simulador', s.unidad_id, s.etiqueta,
               MAX(CASE WHEN s.maximo > 0 THEN s.puntaje * 10.0 / s.maximo ELSE 0 END),
               COUNT(*), MAX(s.creado)
        FROM sim_intentos s JOIN users us ON us.id = s.user_id
        GROUP BY s.user_id, s.etiqueta
        ORDER BY nombre COLLATE NOCASE, clase, que
        """
    )
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(["Alumno", "Usuario", "Tipo", "Unidad", "Actividad o test",
                       "Mejor nota (sobre 10)", "Intentos", "Último intento"])
    for f in filas:
        escritor.writerow([
            _celda_csv(f["nombre"]), _celda_csv(f["username"]), f["clase"], f["unidad"],
            _celda_csv(f["que"]), round(f["mejor"], 2), f["intentos"], filtro_fecha(f["ultimo"]),
        ])
    return Response(
        "﻿" + salida.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=notas_aula_bd.csv"},
    )


# ---- usuarios (administrador)


@app.route("/admin/usuarios", methods=["GET", "POST"])
@staff_required
def usuarios():
    datos = {"nombre": "", "username": "", "rol": "alumno"}
    if request.method == "POST":
        if g.user["rol"] != "admin":
            abort(403, "Solo el administrador puede crear cuentas.")
        datos["nombre"] = request.form.get("nombre", "").strip()
        datos["username"] = request.form.get("username", "").strip()
        datos["rol"] = request.form.get("rol", "alumno")
        clave = request.form.get("password", "")
        errores = validar_cuenta(datos["nombre"], datos["username"], clave)
        if datos["rol"] not in ROLES:
            errores.append("Elige un rol válido.")
        if errores:
            for e in errores:
                flash(e, "error")
        else:
            run(
                "INSERT INTO users (username, nombre, password_hash, rol, creado) VALUES (?,?,?,?,?)",
                (datos["username"], datos["nombre"], generate_password_hash(clave), datos["rol"], ahora()),
            )
            flash(f"Cuenta creada para {datos['nombre']}.", "ok")
            return redirect(url_for("usuarios"))
    lista = q(
        """SELECT u.id, u.username, u.nombre, u.rol, u.creado,
                  (SELECT COUNT(*) FROM intentos i WHERE i.user_id = u.id) AS n_act,
                  (SELECT COUNT(*) FROM sim_intentos s WHERE s.user_id = u.id) AS n_sim
           FROM users u ORDER BY CASE u.rol WHEN 'admin' THEN 1 ELSE 2 END,
                                 u.nombre COLLATE NOCASE"""
    )
    return render_template("docente/usuarios.html", lista=lista, datos=datos, active_section="docente")


def _usuario_destino(user_id: int):
    destino = q("SELECT id, nombre, rol FROM users WHERE id = ?", (user_id,), one=True) or abort(404, "No existe ese usuario.")
    return destino


@app.route("/admin/usuarios/<int:user_id>/clave", methods=["POST"])
@staff_required
def usuario_clave(user_id: int):
    destino = _usuario_destino(user_id)
    clave = request.form.get("password", "")
    if len(clave) < 8:
        flash("La contraseña debe tener al menos 8 caracteres.", "error")
    else:
        run("UPDATE users SET password_hash = ? WHERE id = ?", (generate_password_hash(clave), user_id))
        flash(f"Contraseña de {destino['nombre']} actualizada.", "ok")
    return redirect(url_for("usuarios"))


@app.route("/admin/usuarios/<int:user_id>/editar", methods=["POST"])
@admin_required
def usuario_editar(user_id: int):
    destino = q("SELECT * FROM users WHERE id = ?", (user_id,), one=True) or abort(404, "No existe ese usuario.")
    nombre = request.form.get("nombre", "").strip()
    rol = request.form.get("rol", destino["rol"])
    errores = []
    if not nombre or len(nombre) > 80:
        errores.append("El nombre es obligatorio (máximo 80 caracteres).")
    if rol not in ROLES:
        errores.append("Elige un rol válido.")
    if destino["rol"] == "admin" and rol != "admin":
        otros = q("SELECT COUNT(*) AS n FROM users WHERE rol = 'admin' AND id <> ?", (user_id,), one=True)["n"]
        if not otros:
            errores.append("No se puede quitar el rol de administrador a la única cuenta que lo tiene.")
    if errores:
        for e in errores:
            flash(e, "error")
    else:
        run("UPDATE users SET nombre = ?, rol = ? WHERE id = ?", (nombre, rol, user_id))
        flash("Cuenta actualizada.", "ok")
    return redirect(url_for("usuarios"))


@app.route("/admin/usuarios/<int:user_id>/eliminar", methods=["POST"])
@admin_required
def usuario_eliminar(user_id: int):
    destino = q("SELECT id, nombre, rol FROM users WHERE id = ?", (user_id,), one=True) or abort(404, "No existe ese usuario.")
    if destino["id"] == g.user["id"]:
        flash("No puedes eliminar tu propia cuenta.", "error")
    elif destino["rol"] == "admin" and not q(
        "SELECT COUNT(*) AS n FROM users WHERE rol = 'admin' AND id <> ?", (user_id,), one=True
    )["n"]:
        flash("No se puede eliminar la única cuenta de administrador.", "error")
    else:
        run("DELETE FROM users WHERE id = ?", (user_id,))
        flash(f"Se eliminó la cuenta de {destino['nombre']} y sus notas.", "ok")
    return redirect(url_for("usuarios"))


@app.cli.command("resetear-clave")
def cli_resetear_clave():
    """Cambia la contraseña de un usuario desde la terminal."""
    import getpass
    usuario = input("Usuario: ").strip()
    clave = getpass.getpass("Nueva contraseña (mínimo 8 caracteres): ")
    if len(clave) < 8:
        print("La contraseña debe tener al menos 8 caracteres.")
        return
    cur = run("UPDATE users SET password_hash = ? WHERE username = ?", (generate_password_hash(clave), usuario))
    print("Contraseña actualizada." if cur.rowcount else "No existe ese usuario.")


preparar_bd()

if __name__ == "__main__":
    app.run(host=os.environ.get("AULA_HOST", "127.0.0.1"), port=int(os.environ.get("AULA_PORT", "5000")),
            debug=os.environ.get("AULA_DEBUG") == "1")
