"""Esquema de la base de datos (SQLite) y migraciones."""

ESQUEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nombre        TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    rol           TEXT NOT NULL CHECK (rol IN ('admin', 'alumno')),
    creado        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS unidades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    numero      INTEGER NOT NULL,
    titulo      TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS temas (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    unidad_id INTEGER NOT NULL REFERENCES unidades(id) ON DELETE CASCADE,
    orden     INTEGER NOT NULL DEFAULT 1,
    titulo    TEXT NOT NULL,
    objetivo  TEXT NOT NULL DEFAULT '',
    contenido TEXT NOT NULL DEFAULT '',
    fuente    TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS repasos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    tema_id   INTEGER NOT NULL REFERENCES temas(id) ON DELETE CASCADE,
    orden     INTEGER NOT NULL DEFAULT 1,
    pregunta  TEXT NOT NULL,
    respuesta TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS actividades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tema_id     INTEGER NOT NULL REFERENCES temas(id) ON DELETE CASCADE,
    titulo      TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    creada_por  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    creada      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS preguntas (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    actividad_id INTEGER NOT NULL REFERENCES actividades(id) ON DELETE CASCADE,
    orden        INTEGER NOT NULL DEFAULT 1,
    tipo         TEXT NOT NULL CHECK (tipo IN ('opcion', 'vf', 'completar', 'ordenar')),
    contexto     TEXT NOT NULL DEFAULT '',
    enunciado    TEXT NOT NULL,
    opciones     TEXT,
    respuesta    TEXT,
    explicacion  TEXT NOT NULL DEFAULT '',
    puntos       REAL NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS intentos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    actividad_id INTEGER NOT NULL REFERENCES actividades(id) ON DELETE CASCADE,
    puntaje      REAL NOT NULL,
    maximo       REAL NOT NULL,
    detalle      TEXT NOT NULL,
    creado       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vistos (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    tema_id INTEGER NOT NULL REFERENCES temas(id) ON DELETE CASCADE,
    creado  TEXT NOT NULL,
    PRIMARY KEY (user_id, tema_id)
);

-- Videos de clase que el alumno ya abrió (el video se identifica por el nombre de su archivo).
CREATE TABLE IF NOT EXISTS videos_vistos (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    video   TEXT NOT NULL,
    creado  TEXT NOT NULL,
    PRIMARY KEY (user_id, video)
);

-- Simulador de ejercicios: cada código que entrega un alumno y su calificación por rúbrica.
CREATE TABLE IF NOT EXISTS ej_intentos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    test      INTEGER NOT NULL,
    variante  TEXT NOT NULL,
    codigo    TEXT NOT NULL,
    puntaje   REAL NOT NULL,
    maximo    REAL NOT NULL,
    detalle   TEXT NOT NULL,
    segundos  INTEGER,
    creado    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_ej_intentos_user ON ej_intentos(user_id, test);

-- Banco de preguntas del simulador: una fila por pregunta disponible de la unidad.
CREATE TABLE IF NOT EXISTS banco (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    unidad_id   INTEGER NOT NULL REFERENCES unidades(id) ON DELETE CASCADE,
    tema_id     INTEGER REFERENCES temas(id) ON DELETE SET NULL,
    tipo        TEXT NOT NULL CHECK (tipo IN ('opcion', 'vf', 'completar', 'ordenar')),
    contexto    TEXT NOT NULL DEFAULT '',
    enunciado   TEXT NOT NULL,
    opciones    TEXT,
    respuesta   TEXT,
    explicacion TEXT NOT NULL DEFAULT '',
    puntos      REAL NOT NULL DEFAULT 1,
    creada_por  INTEGER REFERENCES users(id) ON DELETE SET NULL
);

-- Banco del simulador del examen: las preguntas del examen de la materia.
CREATE TABLE IF NOT EXISTS examen (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    numero      INTEGER NOT NULL,
    tipo        TEXT NOT NULL CHECK (tipo IN ('opcion', 'vf', 'completar', 'ordenar')),
    contexto    TEXT NOT NULL DEFAULT '',
    enunciado   TEXT NOT NULL,
    opciones    TEXT,
    respuesta   TEXT,
    explicacion TEXT NOT NULL DEFAULT '',
    puntos      REAL NOT NULL DEFAULT 1,
    creada_por  INTEGER REFERENCES users(id) ON DELETE SET NULL
);

-- Cada test que se arma para un alumno: guarda qué preguntas le tocaron y en qué orden.
CREATE TABLE IF NOT EXISTS sim_sesiones (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    origen    TEXT NOT NULL DEFAULT 'curso' CHECK (origen IN ('curso', 'examen')),
    unidad_id INTEGER REFERENCES unidades(id) ON DELETE SET NULL,
    etiqueta  TEXT NOT NULL,
    ids       TEXT NOT NULL,
    semilla   INTEGER NOT NULL,
    creado    TEXT NOT NULL,
    cerrado   TEXT
);

CREATE TABLE IF NOT EXISTS sim_intentos (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    sesion_id INTEGER REFERENCES sim_sesiones(id) ON DELETE SET NULL,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    unidad_id INTEGER REFERENCES unidades(id) ON DELETE SET NULL,
    etiqueta  TEXT NOT NULL,
    puntaje   REAL NOT NULL,
    maximo    REAL NOT NULL,
    segundos  INTEGER,
    detalle   TEXT NOT NULL,
    creado    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_temas_unidad      ON temas(unidad_id, orden);
CREATE INDEX IF NOT EXISTS ix_actividades_tema  ON actividades(tema_id);
CREATE INDEX IF NOT EXISTS ix_preguntas_act     ON preguntas(actividad_id, orden);
CREATE INDEX IF NOT EXISTS ix_intentos_user_act ON intentos(user_id, actividad_id);
CREATE INDEX IF NOT EXISTS ix_banco_unidad      ON banco(unidad_id, tipo);
CREATE INDEX IF NOT EXISTS ix_examen_numero     ON examen(numero);
CREATE INDEX IF NOT EXISTS ix_sim_ses_user      ON sim_sesiones(user_id, cerrado);
CREATE INDEX IF NOT EXISTS ix_sim_int_user      ON sim_intentos(user_id, unidad_id);
"""


def migrar(conexion) -> list[str]:
    """Adapta una base de datos creada por una versión anterior. Devuelve lo que cambió."""
    cambios = []
    fila = conexion.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
    ).fetchone()
    if fila and "'admin'" not in fila[0]:
        # La restricción CHECK antigua solo admitía docente y alumno: se reconstruye la tabla.
        conexion.executescript(
            """
            PRAGMA foreign_keys = OFF;
            BEGIN;
            CREATE TABLE users_nueva (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
                nombre        TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                rol           TEXT NOT NULL CHECK (rol IN ('admin', 'docente', 'alumno')),
                creado        TEXT NOT NULL
            );
            INSERT INTO users_nueva (id, username, nombre, password_hash, rol, creado)
                SELECT id, username, nombre, password_hash, rol, creado FROM users;
            DROP TABLE users;
            ALTER TABLE users_nueva RENAME TO users;
            COMMIT;
            PRAGMA foreign_keys = ON;
            """
        )
        cambios.append("se agregó el rol de administrador a las cuentas existentes")
    # Ya no hay rol de docente: esas cuentas pasan a ser de administrador.
    if fila and conexion.execute("SELECT 1 FROM users WHERE rol = 'docente'").fetchone():
        conexion.execute("UPDATE users SET nombre = 'Administrador' WHERE rol = 'docente' AND nombre = 'Docente'")
        conexion.execute("UPDATE users SET rol = 'admin' WHERE rol = 'docente'")
        conexion.commit()
        cambios.append("las cuentas de docente pasaron a ser de administrador")
    nuevas = [
        ("preguntas", "contexto", "TEXT NOT NULL DEFAULT ''"),
        ("banco", "contexto", "TEXT NOT NULL DEFAULT ''"),
        ("sim_sesiones", "origen", "TEXT NOT NULL DEFAULT 'curso'"),
    ]
    for tabla, columna, tipo in nuevas:
        existe = conexion.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabla,)
        ).fetchone()
        if not existe:
            continue
        columnas = {fila[1] for fila in conexion.execute(f"PRAGMA table_info({tabla})")}
        if columna not in columnas:
            conexion.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
            conexion.commit()
            cambios.append(f"se agregó la columna {columna} a la tabla {tabla}")
    return cambios
