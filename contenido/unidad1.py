from .helpers import completar, opcion, ordenar, vf

UNIDAD = {
    "numero": 1,
    "titulo": "Introducción a DDL y DML",
    "descripcion": "Definición y manipulación de datos, consultas SELECT, funciones de agregado, joins y subconsultas.",
    "temas": [
        # ------------------------------------------------------------------ S1
        {
            "titulo": "Lenguaje de definición de datos (DDL)",
            "fuente": "S1",
            "objetivo": "Identificar los conocimientos básicos de bases de datos y reconocer las sentencias que se utilizan en el lenguaje para definir datos en una base de datos.",
            "contenido": r"""
## SQL, DDL y DML
**SQL** (ANSI) es el lenguaje de consulta de las bases de datos relacionales. Sus sentencias se dividen en dos grupos:

| Grupo | Significado | Sentencias |
|---|---|---|
| DDL | Lenguaje de definición de datos | `CREATE` (crear), `ALTER` (modificar), `DROP` (eliminar) y `CONSTRAINT` (restricciones) |
| DML | Lenguaje de manipulación de datos | `INSERT` (insertar), `UPDATE` (actualizar), `SELECT` (consultar), `DELETE` (eliminar) |

El DDL se ocupa de la **estructura** de los objetos de la base de datos: crear, modificar o borrar tablas y otros objetos. El DML trabaja con los **datos** que viven dentro de esa estructura.

> SQL no distingue entre mayúsculas y minúsculas: da igual cómo se escriba una palabra reservada. El punto y coma indica el final de una instrucción (en T-SQL es opcional en la mayoría de los casos).

## Archivos de una base de datos en SQL Server
| Archivo | Qué contiene | Extensión recomendada |
|---|---|---|
| Datos primario | Las tablas del sistema y los datos de la base de datos | `.mdf` (master data file) |
| Datos secundarios | Todos los archivos de datos menos el primario | `.ndf` |
| Log | La información necesaria para el proceso de recuperación de la base de datos | `.ldf` (log data file) |

## Creación de bases de datos
En clase se ven tres formas: la **simple**, la que **especifica los archivos** y la que no define el tamaño máximo (`MAXSIZE`).

```sql
-- Forma simple: SQL Server crea los archivos con valores por defecto
CREATE DATABASE mytest;
GO

-- Especificando los archivos primario (.mdf) y de log (.ldf)
CREATE DATABASE mytest
ON PRIMARY
(
    NAME = mytest_data,
    FILENAME = 'C:\Datos\mytest.mdf',
    SIZE = 10MB,
    MAXSIZE = 50MB,
    FILEGROWTH = 5MB
)
LOG ON
(
    NAME = mytest_log,
    FILENAME = 'C:\Datos\mytest.ldf',
    SIZE = 5MB,
    MAXSIZE = 25MB,
    FILEGROWTH = 5MB
);
GO
```

Si no se especifica `MAXSIZE`, el archivo puede crecer hasta llenar el disco.

## Creación de tablas
Una tabla se define en tres pasos:
1. Dar el nombre de la tabla.
2. Definir cada columna, posiblemente con **restricciones de columna**.
3. Definir las **restricciones de tabla**.

Las tablas pueden incluir propiedades que aseguran la integridad de los datos: tipos de datos, `NOT NULL`, `DEFAULT`, restricciones e índices.

La cláusula `CONSTRAINT` se usa en `CREATE TABLE` y `ALTER TABLE` para crear o eliminar restricciones. Las restricciones definen reglas sobre los valores permitidos en las columnas y son el mecanismo estándar para asegurar la integridad de los datos.

| Tipo | Cómo se declara | Alcance |
|---|---|---|
| Restricción de columna | Como parte de la definición de la columna | Solo esa columna |
| Restricción de tabla | Independiente de las definiciones de columna | Puede aplicarse a más de una columna |

## Las cuatro restricciones de SQL Server
| Restricción | Para qué sirve |
|---|---|
| `PRIMARY KEY` | Identifica unívocamente cada fila. Una tabla tiene **una sola** y ninguna columna que participe puede aceptar `NULL`. |
| `FOREIGN KEY` | Una o varias columnas que establecen y aseguran la conexión entre dos tablas. |
| `UNIQUE` | Evita valores duplicados en columnas que no participan de la clave primaria. |
| `CHECK` | Integridad de dominio: limita los valores que acepta una columna. |

`DEFAULT` no es una de las cuatro, pero completa el grupo: establece un valor por defecto para la columna si no se le asigna ninguno.

```sql
CREATE TABLE Cargo (
    idCargo  INT IDENTITY(1,1) PRIMARY KEY,
    nomCargo VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE Empleado (
    idEmpleado  INT IDENTITY(1,1),
    nomEmpleado VARCHAR(60) NOT NULL,
    sueldo      DECIMAL(8,2) NOT NULL DEFAULT 0,
    idCargo     INT NOT NULL,
    CONSTRAINT PK_Empleado PRIMARY KEY (idEmpleado),
    CONSTRAINT FK_Empleado_Cargo FOREIGN KEY (idCargo) REFERENCES Cargo (idCargo),
    CONSTRAINT CK_Empleado_Sueldo CHECK (sueldo >= 0)
);
```

## Alteración de tablas y restricciones
```sql
-- Agregar una columna
ALTER TABLE Empleado ADD telefono VARCHAR(15) NULL;

-- Agregar una restricción
ALTER TABLE Empleado ADD CONSTRAINT UQ_Empleado_Nombre UNIQUE (nomEmpleado);

-- Eliminar una restricción
ALTER TABLE Empleado DROP CONSTRAINT UQ_Empleado_Nombre;

-- Eliminar la tabla completa
DROP TABLE Empleado;
```
""",
            "repasos": [
                ("¿Cuáles son los dos tipos de sentencias principales de SQL?", "Lenguaje de Definición de Datos (DDL) y Lenguaje de Manipulación de Datos (DML)."),
                ("¿Qué se debe tener en cuenta antes de crear una tabla?", "El nombre de la tabla, el nombre de cada columna, el tipo y tamaño de los datos de cada columna, la información adicional y las restricciones."),
                ("¿Qué establece la restricción DEFAULT?", "Un valor por defecto para esa columna, si no se le asigna ninguno."),
                ("¿Qué extensión se recomienda para el archivo de datos primario, el secundario y el de log?", "`.mdf` para el primario, `.ndf` para los secundarios y `.ldf` para el log."),
            ],
            "actividades": [
                {
                    "titulo": "Autoevaluación: DDL",
                    "descripcion": "Repasa las sentencias DDL, las restricciones y los archivos de una base de datos.",
                    "preguntas": [
                        opcion("¿Qué sentencia DDL se usa para modificar la estructura de una tabla que ya existe?",
                               ["CREATE", "ALTER", "DROP", "SELECT"], 1,
                               "`CREATE` crea, `ALTER` modifica y `DROP` elimina objetos. `SELECT` es DML."),
                        vf("Una tabla puede tener solo una restricción PRIMARY KEY, y ninguna columna que participa de la clave primaria puede aceptar valores nulos.", True,
                           "Es la regla de la clave primaria vista en clase."),
                        opcion("La restricción UNIQUE sirve para:",
                               ["Asegurar que no se ingresen valores duplicados en columnas que no participan de la clave primaria",
                                "Limitar los valores que acepta una columna",
                                "Establecer la conexión entre dos tablas",
                                "Asignar un valor por defecto a una columna"], 0,
                               "Limitar valores es `CHECK`; conectar tablas es `FOREIGN KEY`; el valor por defecto es `DEFAULT`."),
                        completar("La extensión recomendada para el archivo de datos primario de SQL Server es ______.", ["mdf", ".mdf"],
                                  "mdf significa master data file."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S2
        {
            "titulo": "Lenguaje de manipulación de datos (DML)",
            "fuente": "S2",
            "objetivo": "Elaborar registros de datos con sentencias de manipulación de datos y aplicar sentencias para modificar y eliminar registros de una base de datos sin inconvenientes.",
            "contenido": r"""
## Las cuatro sentencias DML
| Sentencia | Para qué se usa |
|---|---|
| `SELECT` | Consultar registros que cumplan un criterio determinado |
| `INSERT` | Cargar datos en la base de datos |
| `UPDATE` | Modificar los valores de los campos y registros especificados |
| `DELETE` | Eliminar registros de una tabla |

```sql
INSERT INTO Articulos (nomArticulo, pvp) VALUES ('CARPETA', 11);

UPDATE Articulos SET nomArticulo = 'APARADOR', cantidad = 2 WHERE idArt = 103;

DELETE FROM Articulos WHERE idArt = 103;

SELECT idArt, nomArticulo, pvp FROM Articulos WHERE pvp > 5 ORDER BY pvp DESC;
```

> `UPDATE` y `DELETE` sin `WHERE` afectan a **todas** las filas de la tabla. Revisa siempre la condición antes de ejecutar.

## Fundamentos del SQL
### Cláusulas
| Cláusula | Uso |
|---|---|
| `FROM` | Especifica la tabla de la cual se seleccionan los registros |
| `WHERE` | Especifica las condiciones que deben reunir los registros |
| `GROUP BY` | Separa los registros seleccionados en grupos específicos |
| `HAVING` | Expresa la condición que debe satisfacer cada grupo |
| `ORDER BY` | Ordena los registros seleccionados según un orden específico |

### Operadores
- **Aritméticos**: suma `+`, resta `-`, producto `*`, división `/`. La exponenciación se escribe `^` en SQL estándar, pero en T-SQL se usa la función `POWER()`.
- **Lógicos**: `AND` (y lógico: verdadero solo si ambas condiciones son ciertas), `OR` (verdadero si alguna es cierta) y `NOT` (negación).
- **Relacionales**: `IN`, `LIKE`, `BETWEEN` (además de `=`, `<>`, `<`, `>`, `<=`, `>=`).

### Funciones de agregado
`MIN`, `MAX`, `SUM`, `COUNT`, `AVG`.

### Predicados
`EXISTS`, `ANY`, `ALL`, `LIKE`, `BETWEEN ... AND`.

### Tipos de datos
Cada columna tiene un tipo de dato, que define el contenido que puede almacenar. Según el tipo importan además:
- **Longitud o tamaño**: la capacidad del valor almacenado.
- **Precisión** (solo números): la cantidad de dígitos que puede tener el valor.
- **Escala** (solo números): la cantidad de dígitos a la derecha de la coma decimal.

Por ejemplo, `DECIMAL(8,2)` tiene precisión 8 y escala 2.
""",
            "repasos": [
                ("¿Qué hace la sentencia SELECT?", "Selecciona datos de una base de datos y guarda el resultado en una tabla llamada result-set."),
                ("¿Para qué sirve WHERE?", "Para extraer solo los registros que cumplen una condición. Funciona como un filtro."),
                ("¿Cómo ordena ORDER BY por defecto y cómo se invierte?", "De forma ascendente por defecto. Para orden descendente se agrega `DESC`."),
                ("¿Cuál es la sintaxis de la sentencia DELETE?", "`DELETE FROM tabla WHERE condición;`"),
                ("¿Qué sentencia nunca actualiza el mismo registro dos veces?", "`UPDATE`: en una misma ejecución actualiza cada registro una sola vez."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: fundamentos del DML",
                    "descripcion": "Cláusulas, operadores y sentencias DML.",
                    "preguntas": [
                        opcion("¿Qué cláusula se usa para especificar las condiciones que deben cumplir los registros que se van a seleccionar?",
                               ["FROM", "WHERE", "GROUP BY", "ORDER BY"], 1,
                               "`FROM` indica la tabla; `WHERE` filtra registros."),
                        opcion("Si no se indica nada, ¿cómo ordena ORDER BY los resultados?",
                               ["De forma descendente", "De forma ascendente", "Al azar", "Por la clave primaria"], 1,
                               "Es ascendente por defecto; `DESC` invierte el orden."),
                        completar("La cláusula ______ expresa la condición que debe satisfacer cada grupo.", ["having"],
                                  "`HAVING` filtra grupos; `WHERE` filtra registros."),
                        vf("Ejecutar DELETE FROM Articulos; sin WHERE elimina todos los registros de la tabla.", True,
                           "Sin condición, `DELETE` afecta a todas las filas."),
                        opcion("¿Cuál de estos NO es una función de agregado?",
                               ["COUNT", "AVG", "LIKE", "MAX"], 2,
                               "`LIKE` es un predicado de comparación de cadenas."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S3
        {
            "titulo": "Recuperación de datos con SELECT",
            "fuente": "S3",
            "objetivo": "Reconocer las diferentes formas de consultar una base de datos y elaborar consultas básicas y anidadas para obtener registros mediante subconsultas.",
            "contenido": r"""
## La sentencia SELECT
Es el comando más utilizado y la forma fundamental de consultar datos. Selecciona registros y columnas de las tablas. Básicamente se compone de tres palabras reservadas:
- `SELECT`: especifica las columnas.
- `FROM`: especifica las tablas.
- `WHERE`: especifica los registros.

`SELECT *` recupera todas las columnas.

### Sintaxis básica
```sql
SELECT [ALL | DISTINCT] <columnas, operaciones y variables>
[FROM]     <lista de tablas que serán evaluadas>
[WHERE]    <criterios que deben cumplirse para seleccionar registros>
[GROUP BY] <columnas para agrupar funciones agregadas>
[HAVING]   <criterios que deben cumplirse para las funciones agregadas>
[ORDER BY] <cómo deben ordenarse los resultados>
```

`DISTINCT` elimina los valores duplicados de la lista de columnas.

## Operadores de consulta
- **Numéricos** (ejecutan cómputos con columnas o constantes): `+`, `-`, `*`, `/`, `%` (módulo).
- **Comparativos** (contrastan dos expresiones): `=`, `<>` (o `!=`), `>`, `<`, `>=`, `<=`.

### Listas con IN
`IN` busca coincidencias con una lista de valores.
```sql
SELECT nomEmpleado FROM Empleado WHERE idCargo IN (1, 3, 5);
```

### Cadenas con LIKE
`LIKE` busca por subcadenas y usa cuatro caracteres comodín:
| Comodín | Representa |
|---|---|
| `%` | Cualquier cadena de cero o más caracteres |
| `_` | Un solo carácter cualquiera |
| `[ ]` | Un carácter dentro de un rango o conjunto, por ejemplo `[a-f]` |
| `[^ ]` | Un carácter que **no** esté en el rango o conjunto |

```sql
SELECT nomEmpleado FROM Empleado WHERE nomEmpleado LIKE 'Ma%';
```

### Valores desconocidos con NULL
Un `NULL` significa ausencia de valor en una columna. Para buscarlo se usa `IS NULL` (nunca `= NULL`). En orden ascendente, el `NULL` aparece primero.
```sql
SELECT nomEmpleado FROM Empleado WHERE telefono IS NULL;
```

## Manipulación de datos en el SELECT
La unidad incluye datos numéricos (operadores y funciones matemáticas), alfanuméricos, de fecha y tiempo, y funciones del sistema. Algunos ejemplos de apoyo para la lluvia de ideas de la clase:

| Tipo | Funciones frecuentes en T-SQL |
|---|---|
| Matemáticas | `ABS`, `ROUND`, `POWER`, `SQRT` |
| Alfanuméricas | `UPPER`, `LOWER`, `LEN`, `SUBSTRING`, `LTRIM`, `RTRIM`, `REPLACE` |
| Fecha y hora | `GETDATE`, `DATEADD`, `DATEDIFF`, `YEAR`, `MONTH`, `DAY` |
| Del sistema | `SYSTEM_USER`, `HOST_NAME()` |

## Consultas con varias tablas: JOIN
Las tablas contienen datos específicos cada una, pero al enlazarlas se presenta información completa. Se relacionan por las **claves primaria y foránea**, que por lo general tienen el mismo nombre. Si la relación no se indica en la consulta, los datos salen duplicados.

```sql
-- Con JOIN
SELECT nomEmpleado, nomCargo
FROM Empleado JOIN Cargo
     ON (Empleado.idCargo = Cargo.idCargo);

-- Sin JOIN: la relación va en el WHERE
SELECT nomEmpleado, nomCargo
FROM Empleado, Cargo
WHERE Empleado.idCargo = Cargo.idCargo;
```
""",
            "repasos": [
                ("¿Qué consulta recupera las columnas pub_id, pub_name, city y state de la tabla publishers de la base de datos Pubs?", "`SELECT pub_id, pub_name, city, state FROM publishers;`"),
                ("¿Qué palabra elimina los valores duplicados de la lista de columnas del SELECT?", "`DISTINCT`."),
                ("¿Qué categorías forman las sentencias SQL y qué hace DELETE?", "DDL y DML. `DELETE` elimina registros de una tabla; no libera por sí mismo el espacio asignado a esos registros."),
            ],
            "actividades": [
                {
                    "titulo": "Práctica: consultas SELECT",
                    "descripcion": "Cláusulas, comodines, NULL y JOIN.",
                    "preguntas": [
                        completar("La palabra reservada ______ elimina los valores duplicados de la lista de columnas de un SELECT.", ["distinct"],
                                  "`SELECT DISTINCT columna FROM tabla`."),
                        opcion("¿Qué comodín de LIKE representa una cadena de cero o más caracteres?",
                               ["%", "_", "[ ]", "[^ ]"], 0,
                               "`_` representa un solo carácter."),
                        vf("Para seleccionar registros con valores nulos se escribe WHERE columna = NULL.", False,
                           "Se usa `IS NULL`."),
                        vf("Si al consultar dos tablas no se relacionan sus claves, los datos salen duplicados.", True,
                           "Sin la condición de relación se combinan todas las filas de una tabla con todas las de la otra."),
                        ordenar("Ordena las cláusulas de una consulta SELECT completa en el orden en que se escriben.",
                                ["SELECT", "FROM", "WHERE", "GROUP BY", "HAVING", "ORDER BY"],
                                "El orden de escritura es SELECT, FROM, WHERE, GROUP BY, HAVING, ORDER BY."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S4
        {
            "titulo": "SELECT con funciones agregadas, GROUP BY y subconsultas",
            "fuente": "S4",
            "objetivo": "Reconocer las funciones agregadas (SUM, COUNT, AVG) y la cláusula GROUP BY para analizar datos, y comprender y aplicar subconsultas para resolver consultas complejas.",
            "contenido": r"""
## Funciones agregadas
Las funciones agregadas (también llamadas de conjunto) **resumen** una columna de resultados.

| Función | Resultado |
|---|---|
| `SUM` | Sumatoria |
| `AVG` | Promedio |
| `COUNT` | Conteo de registros |
| `MIN` / `MAX` | Valor mínimo / máximo |

Se aceptan en la lista del `SELECT` y en `HAVING` (también existía la cláusula `COMPUTE`, que ya no está en las versiones recientes de SQL Server).

```sql
SELECT PrecioProm = AVG(Precio),
       TotalVtas  = SUM(Total)
FROM Productos
WHERE Descripcion LIKE 'Computador%';
```

## GROUP BY y HAVING
`GROUP BY` organiza los datos en **grupos**: puede agrupar por una columna o una expresión, se usa típicamente con funciones agregadas y produce un registro por cada grupo distinto.

`HAVING` restringe los grupos que se presentan según una condición. Es similar a `WHERE`, pero actúa sobre grupos y permite funciones agregadas.

Reglas vistas en clase:
- Cada columna **no agregada** de la lista del `SELECT` debe aparecer en el `GROUP BY`. Si no, la consulta da error.
- `GROUP BY` puede incluir expresiones.
- `GROUP BY ALL` presenta todos los grupos, aunque el `WHERE` los haya excluido.
- Las columnas del `HAVING` deben retornar un solo valor.
- Una consulta con `HAVING` debe tener `GROUP BY`. (En T-SQL, sin `GROUP BY` el `HAVING` trata toda la tabla como un grupo, pero la regla de clase es llevar ambos.)

```sql
SELECT Producto    = A.Prod_Descripcion,
       TotalCant   = SUM(B.Cantidad),
       TotalVtas   = SUM(B.Total),
       UltFactura  = MAX(B.Num_Factura)
FROM Producto A, Det_Factura B
WHERE A.Prod_Codigo = B.Prod_Codigo
GROUP BY A.Prod_Descripcion
HAVING SUM(B.Total) >= 500;
```

## Ordenar resultados
`ORDER BY` ordena por una o más columnas, en forma ascendente (`ASC`) o descendente (`DESC`). Se puede indicar la columna por su posición en la lista:
```sql
SELECT au_id, au_lname, city, zip
FROM authors
ORDER BY 3, 4 DESC;
```

## Correlacionando datos: tipos de JOIN
| Tipo | Qué devuelve |
|---|---|
| **INNER JOIN** | Solo los registros que satisfacen la condición del join. Puede ser EquiJoin (compara por igualdad y muestra todas las columnas) o Natural Join (muestra una sola vez las columnas del join) |
| **CROSS JOIN** | Todas las combinaciones de registros de las tablas. Total = registros de la tabla 1 × registros de la tabla N |
| **LEFT OUTER JOIN** | Todos los registros de la primera tabla, tengan o no correspondencia en la segunda |
| **RIGHT OUTER JOIN** | Todos los registros de la segunda tabla, tengan o no correspondencia en la primera |
| **FULL OUTER JOIN** | Todos los registros de ambas tablas, tengan o no correspondencia |

Los outer joins permiten restringir los registros de una tabla sin restringir los de la otra, y sirven para detectar qué claves primarias y foráneas están fuera de sincronización.

```sql
SELECT pub_name, title
FROM titles CROSS JOIN publishers;

-- Joins con más de dos tablas
SELECT au_lname, title
FROM authors AS A, titleauthor AS TA, titles AS T
WHERE A.au_id = TA.au_id
  AND T.title_id = TA.title_id
  AND A.state <> 'CA'
ORDER BY au_lname, au_fname;
```

## Subconsultas
Una **subconsulta** es un `SELECT` que devuelve uno o varios valores y se especifica como una expresión dentro de un `SELECT`, `INSERT`, `UPDATE` o `DELETE`, o dentro de otra subconsulta.

- **`IN`**: el valor de la columna se encuentra en el conjunto que devuelve la subconsulta.
- **`NOT IN`**: el valor no se encuentra en ese conjunto.
- **Operadores de comparación** (`=`, `>`, ...): la subconsulta debe devolver **exactamente un valor**. Si devolviera varios se produce un error y habría que usar `IN`.

```sql
-- Autores con al menos un libro cuyo porcentaje de distribución es menor a 50
SELECT au_lname
FROM authors
WHERE au_id IN (SELECT au_id FROM titleauthor WHERE royaltyper < 50);

-- Editores que no han publicado libros de 'Empresa'
SELECT pub_name
FROM publishers
WHERE pub_id NOT IN (SELECT pub_id FROM titles WHERE type = 'Empresa');
```
""",
            "repasos": [
                ("¿Qué pasa si una columna del SELECT no es agregada y no está en el GROUP BY?", "La consulta no se ejecuta y devuelve un error."),
                ("¿Cuál es la diferencia entre WHERE y HAVING?", "`WHERE` filtra registros antes de agrupar; `HAVING` filtra los grupos según una condición (permite funciones agregadas)."),
                ("¿Qué devuelve un CROSS JOIN?", "Todas las combinaciones de registros de las tablas: registros de la tabla 1 por registros de la tabla N."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: agregadas, JOIN y subconsultas",
                    "descripcion": "GROUP BY, HAVING, tipos de JOIN y subconsultas.",
                    "preguntas": [
                        vf("Toda columna del SELECT que no forma parte de una función agregada debe aparecer en el GROUP BY.", True,
                           "Si no, la consulta da error."),
                        opcion("¿Qué cláusula restringe los grupos que se presentan según una condición sobre funciones agregadas?",
                               ["WHERE", "ORDER BY", "HAVING", "DISTINCT"], 2,
                               "`WHERE` actúa sobre registros; `HAVING` sobre grupos."),
                        completar("El ______ JOIN produce todas las combinaciones de registros de las tablas participantes.", ["cross", "cross join"],
                                  "Total de filas = registros de la tabla 1 × registros de la tabla N."),
                        opcion("Para obtener todos los registros de la primera tabla, tengan o no correspondencia en la segunda, se usa:",
                               ["INNER JOIN", "CROSS JOIN", "LEFT OUTER JOIN", "RIGHT OUTER JOIN"], 2,
                               "`LEFT` conserva todos los de la tabla de la izquierda (la primera)."),
                        vf("Una subconsulta usada con el operador = puede devolver varios valores.", False,
                           "Debe devolver exactamente un valor; si pueden ser varios se usa `IN`."),
                    ],
                }
            ],
        },
    ],
}
