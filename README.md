# Aula BD

Plataforma de estudio para **Administración de Base de Datos** (SQL Server / Transact-SQL),
hecha con Python y Flask.

Esta entrega incluye: el contenido de las presentaciones por unidades, tres niveles de usuario,
actividades por tema, el **simulador por unidad** (varios tests de 15 preguntas variadas) y el
**simulador del examen** (las 135 preguntas del examen de la materia, con sus diagramas y códigos).

## Cómo ejecutarla

Necesitas Python 3.10 o superior.

```
python -m venv .venv
.venv\Scripts\activate          (en Linux o Mac: source .venv/bin/activate)
pip install -r requirements.txt
python app.py
```

Abre http://127.0.0.1:5000

### Verla en línea

Está publicada en dos direcciones; las dos tienen la app completa y los videos de clase:

- Cloudflare: **https://querylab-7gg.pages.dev/**
- GitHub Pages: **https://diego20066.github.io/querylab/**

La app corre completa dentro del navegador (ver «Página en GitHub Pages» al final).

### Cuentas

Se crean solas la primera vez:

| Rol | Usuario | Contraseña |
|---|---|---|
| Administrador | `dmoreirai` | `unemi2006` |
| Administrador | `obermeo` | `unemi2026` |

Los **alumnos** crean su propia cuenta desde la pantalla de acceso.

Estas dos contraseñas están escritas en `app.py` (en `CUENTAS_INICIALES`), así que cualquiera
que tenga los archivos puede entrar: cámbialas desde **Usuarios** al entrar por primera vez.
También puedes fijarlas antes del primer arranque con las variables `AULA_CLAVE_ADMIN` y
`AULA_CLAVE_OBERMEO`. Si olvidas una: `flask --app app resetear-clave`.

## Qué puede hacer cada rol

| | Administrador | Alumno |
|---|---|---|
| Estudiar, resolver actividades y tests | sí (como vista previa, no guarda nota) | sí |
| Agregar y editar unidades, temas, actividades y bancos de preguntas | sí | no |
| Ver las notas de todos y descargar el CSV | sí | solo las suyas |
| Crear cuentas, cambiar roles, eliminar cuentas y restablecer contraseñas | sí | no |

Las cuentas de docente de versiones anteriores pasan solas a administrador al arrancar.

## Secciones

**Contenido.** Cuatro unidades con 14 temas tomados de las presentaciones S1 a S12 y S14, con
código T-SQL coloreado, tablas, notas y preguntas de repaso. Cada tema tiene su actividad con
calificación inmediata y explicación de cada respuesta.

**Simulador por unidad.** De cada unidad salen varios tests de 15 preguntas variadas (opción múltiple,
verdadero o falso, completar y ordenar):

- Los **tests numerados** no repiten preguntas entre sí y siempre traen las mismas, para poder
  decir «hagan el test 2». Cada 15 preguntas que se agreguen al banco aparece un test más.
- El **test aleatorio** arma uno distinto cada vez.
- El **examen general** mezcla las cuatro unidades.
- En cada test se barajan las opciones, así que la respuesta no queda siempre en el mismo lugar.
  Se guarda la nota y el tiempo que tomó.

**Simulador del examen.** Las 135 preguntas del examen de la materia, repartidas en 9 tests de 15.
Los tests numerados siguen el orden del examen (el test 1 son las preguntas 1 a 15) y el aleatorio
las mezcla todas. 14 de esas preguntas traen el diagrama de tablas y los códigos T-SQL que hay que
analizar, con la explicación del error al calificar.

**Bancos de preguntas.** Es de donde salen los tests y el administrador puede agregar, corregir o eliminar
preguntas en los dos: el banco del curso (231 preguntas, por unidad) y el banco del examen (135). En
cualquier pregunta se puede adjuntar un diagrama o un código para analizar. Las preguntas de las
actividades de cada tema también entran al banco del curso al cargarse el contenido inicial.

**Simulador de ejercicios.** Los cuatro tests prácticos del parcial, uno por tema: (1) eliminaciones
con WHERE, IN, LIKE y BETWEEN; (2) trigger de eliminación en cascada; (3) cursor que actualiza
productos según sus ventas del año actual; (4) procedimiento almacenado con transacciones y manejo
de excepciones. Además, dos componentes prácticos con 7 variantes cada uno: **Componente 1**
(procedimiento que graba o edita con el id generado con ISNULL, o función que devuelve una tabla
filtrada por año) y **Componente 2** (procedimiento que genera ventas aleatorias, o trigger con
cursor que recalcula totales y aplica descuento por edad, con TRY…CATCH). Cada test es un solo
ejercicio que se elige al azar entre varias variantes (6 a 9 por test) sobre las bases de
zapatería, florería y farmacia, con su diagrama. El alumno escribe el
código T-SQL y se califica sobre 10 con una rúbrica: cada criterio dice qué faltó y por qué, y al
final se muestra una solución modelo. La revisión no ejecuta el código (no hace falta SQL Server):
comprueba su estructura, las tablas y columnas del diagrama y el orden de las sentencias. Las
variantes, las soluciones y la rúbrica están en `contenido/ejercicios.py`.

**Videos de clase.** Se leen de la carpeta `videos/`. El número del nombre del archivo es la
semana: `clase 3.mp4` se enlaza con el tema de la presentación S3 y `clase semana 4 y 5.mp4` con
S4 y S5. Aparecen agrupados por unidad, con un reproductor que permite adelantar, y cada tema
muestra el enlace a su clase. Al alumno se le marcan los videos que ya abrió. Para agregar uno,
copia el archivo en `videos/` con la semana en el nombre; no hace falta reiniciar.

## Estructura

```
app.py            rutas, roles, calificación y simulador
db.py             esquema SQLite y migración de la versión anterior
render.py         convierte el texto del docente a HTML de forma segura
contenido/        contenido inicial: unidad1-4.py (temas), banco1-4.py (preguntas del curso)
                  y examen.py (preguntas del examen)
templates/        páginas (docente/ para el panel de administración)
static/           style.css, app.js y fuentes
navegador/        arranque y cargador para que la app corra en el navegador (Pyodide)
construir_pagina.py  arma docs/, la versión publicada en GitHub Pages
docs/             el sitio que publica GitHub Pages (se genera, no se edita a mano)
instance/         base de datos y clave secreta (se crean solas; no las compartas)
```

El contenido inicial se carga solo cuando la base de datos está vacía. Para volver a empezar,
elimina `instance/aula.db`. Si vienes de la versión anterior de la página, la base se actualiza
sola, pero el contenido nuevo (el banco del simulador) no se vuelve a cargar: para tenerlo,
elimina `instance/aula.db` y deja que se cree de nuevo.

## Seguridad

- Contraseñas con hash, sesión con cookie HttpOnly, protección CSRF en todos los formularios
  y bloqueo de un minuto tras cinco intentos fallidos.
- El contenido que escribe el administrador se escapa antes de mostrarse: no puede inyectar HTML ni scripts.
- Las respuestas correctas y las explicaciones nunca se envían al navegador del alumno mientras
  resuelve; el test se arma y se califica en el servidor, y las opciones se barajan por intento.
- Para publicarla en Internet usa HTTPS y define `AULA_HTTPS=1` y `AULA_SECRET_KEY`. No uses el
  servidor de desarrollo: sirve con `waitress` o `gunicorn`.

## Variables de entorno

| Variable | Para qué |
|---|---|
| `AULA_CLAVE_ADMIN`, `AULA_CLAVE_OBERMEO` | Contraseñas iniciales de esas dos cuentas |
| `AULA_SECRET_KEY` | Clave de sesión (si no, se genera en `instance/secret_key`) |
| `AULA_DB` | Ruta de la base de datos |
| `AULA_VIDEOS` | Carpeta de los videos de clase (por defecto `videos/`) |
| `AULA_HOST`, `AULA_PORT` | Dirección y puerto |
| `AULA_HTTPS=1` | Cookies solo por HTTPS |
| `AULA_UTC_OFFSET` | Zona horaria en horas respecto a UTC (por defecto -5, Ecuador) |

## Tipografías

La página usa IBM Plex Serif, IBM Plex Mono y Work Sans, incluidas en `static/fuentes/` para que
se vea igual en cualquier computador y sin pedir nada a Internet. Las tres tienen licencia
SIL Open Font License 1.1; el texto de la licencia está junto a los archivos.

## Página en GitHub Pages (versión en el navegador)

La carpeta `docs/` es QueryLab completo como sitio estático, publicado en
https://diego20066.github.io/querylab/. La misma app de Flask corre dentro del navegador con
[Pyodide](https://pyodide.org) (Python en WebAssembly): se ven las mismas páginas, colores, tests,
Componente 1 y 2, y notas. Cada persona tiene su propia base de datos guardada en su navegador: las
cuentas y las notas no se comparten entre equipos ni las ve el administrador. Los videos no se publican.

Después de cambiar el contenido o el código, vuelve a armarla y súbela; GitHub Pages la publica sola
en uno o dos minutos:

```
python construir_pagina.py
git add -A && git commit -m "Actualizar página" && git push
```

**Videos.** Cloudflare Pages no acepta archivos de más de 25 MB, así que cada clase se parte en
trozos HLS de 10 segundos (con ffmpeg, sin recomprimir) y se reproduce por streaming. Los trozos
se publican en Cloudflare; la versión de GitHub Pages los toma de ahí. Para publicar o actualizar la
versión de Cloudflare (hace falta `winget install Gyan.FFmpeg` y `npx wrangler login` una vez):

```
python construir_pagina.py --cloudflare
npx wrangler pages deploy cloudflare --project-name querylab --branch main --commit-dirty=true
```

GitHub Pages está configurado en *Settings › Pages* con la rama `main` y la carpeta `/docs`. El código
que carga la app en el navegador está en `navegador/`.
