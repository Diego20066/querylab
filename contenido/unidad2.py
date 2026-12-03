from .helpers import completar, opcion, ordenar, vf

UNIDAD = {
    "numero": 2,
    "titulo": "Programación y auditoría en bases de datos",
    "descripcion": "Procedimientos almacenados, funciones, disparadores (triggers) y auditoría de datos.",
    "temas": [
        # ------------------------------------------------------------------ S5
        {
            "titulo": "Procedimientos almacenados",
            "fuente": "S5",
            "objetivo": "Determinar la sintaxis de los procedimientos almacenados para emplear el lenguaje de manipulación de datos sin errores y reutilizar programación a través de código escrito en procedimientos almacenados.",
            "contenido": r"""
## La sentencia CASE
Evalúa condiciones y devuelve un resultado. Hay dos formas:

| Forma | Qué evalúa |
|---|---|
| **CASE sencilla** | Una sola expresión, comparada con un conjunto de expresiones sencillas |
| **CASE de búsqueda** | Un conjunto de expresiones booleanas |

```sql
-- CASE sencilla
SELECT nomEmpleado,
       CASE idCargo
            WHEN 1 THEN 'Gerente'
            WHEN 2 THEN 'Cajero'
            ELSE 'Otro'
       END AS Cargo
FROM Empleado;

-- CASE de búsqueda
SELECT nomEmpleado, sueldo,
       CASE
            WHEN sueldo >= 1000 THEN 'Alto'
            WHEN sueldo >= 500  THEN 'Medio'
            ELSE 'Bajo'
       END AS Nivel
FROM Empleado;
```

## Qué es un procedimiento almacenado
- Es un programa que se ejecuta mediante una sentencia SQL y **se ejecuta en el servidor**.
- No es obligatorio que esté escrito en SQL (puede ser Java, PL/SQL, Transact-SQL).
- Es una de las herramientas más potentes y versátiles de SQL Server.
- Se almacena como parte de la base de datos, bajo un solo nombre, y se procesa como una unidad.
- Puede recibir **parámetros** y realizar distintas acciones según ellos.

Con procedimientos se pueden hacer inserciones, consultas, actualizaciones y eliminaciones de datos.

### Sintaxis
```sql
CREATE PROCEDURE nombre_procedimiento
    @parametro1 tipo_dato [= valor_por_defecto],
    @parametro2 tipo_dato [= valor_por_defecto]
AS
BEGIN
    -- sentencias SQL
END
GO
```

### Procedimiento para insertar datos
```sql
CREATE PROCEDURE usp_InsertarArticulo
    @nomArticulo VARCHAR(50),
    @pvp         DECIMAL(8,2)
AS
BEGIN
    INSERT INTO Articulos (nomArticulo, pvp) VALUES (@nomArticulo, @pvp);
END
GO

EXEC usp_InsertarArticulo 'CARPETA', 11;
```

### Procedimiento para consultas con parámetros
```sql
CREATE PROCEDURE usp_PedidosPorFechas
    @f1 DATETIME,
    @f2 DATETIME
AS
BEGIN
    SELECT *
    FROM Pedidos
    WHERE fechaPedido BETWEEN @f1 AND @f2;
END
GO

EXEC usp_PedidosPorFechas '1996-10-01', '1996-10-10';
```

### Procedimiento con parámetros de salida
Un parámetro de salida se declara con `OUTPUT`, tanto en la definición como al ejecutar el procedimiento.
```sql
CREATE PROCEDURE usp_TotalArticulos
    @minimo INT,
    @total  INT OUTPUT
AS
BEGIN
    SELECT @total = COUNT(*) FROM Articulos WHERE cantidad >= @minimo;
END
GO

DECLARE @resultado INT;
EXEC usp_TotalArticulos 5, @resultado OUTPUT;
SELECT @resultado AS TotalArticulos;
```

## Generación de valores aleatorios
`RAND()` devuelve un número decimal entre 0 y 1. Para obtener un entero en un rango se multiplica y se convierte:
```sql
SELECT CAST(RAND() * 100 AS INT) AS codigo;   -- entero entre 0 y 99
```

## Ventajas de los procedimientos almacenados
- **Rendimiento**: los ejecuta el motor de la base de datos, y no es necesario transportar datos a ninguna parte.
- **Potencia**: permiten operaciones complejas en pocos pasos gracias a su conjunto de instrucciones avanzado.
- **Centralización**: forman parte de la base de datos, están en un lugar central y los puede ejecutar cualquier aplicación con acceso a ella.

La primera vez que se ejecuta un procedimiento se compila, se crea y se guarda en memoria su **plan de ejecución**. Las siguientes veces SQL Server reutiliza ese plan sin volver a compilar.

Según la presentación, un procedimiento almacenado se puede crear con T-SQL, con el Administrador Corporativo de SQL Server, con el asistente para creación de procedimientos o con SQL-DMO. En la práctica se usa T-SQL.
""",
            "repasos": [
                ("¿Cómo se ejecuta un procedimiento almacenado?", "La primera vez que se ejecuta se compila, se crea y se guarda en memoria su plan de ejecución. Luego SQL Server reutiliza ese plan cada vez que se llama al procedimiento, sin compilarlo de nuevo."),
                ("¿Qué proporciona un procedimiento almacenado?", "Acceso fácil a la base de datos: se puede acceder sin conocer los detalles de la arquitectura de tablas; simplemente se ejecutan los procedimientos que llevan a cabo las tareas solicitadas."),
                ("¿Qué diferencia hay entre la CASE sencilla y la CASE de búsqueda?", "La sencilla evalúa una sola expresión contra valores simples; la de búsqueda evalúa un conjunto de expresiones booleanas."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: procedimientos almacenados",
                    "descripcion": "Concepto, parámetros de salida y CASE.",
                    "preguntas": [
                        opcion("¿Dónde se ejecuta un procedimiento almacenado?",
                               ["En el servidor", "En el equipo del cliente", "En el navegador", "En el sistema operativo del cliente"], 0,
                               "Se ejecuta en el servidor, por eso ofrece buen rendimiento."),
                        completar("Para devolver un valor desde un procedimiento almacenado, el parámetro se declara con la palabra ______.", ["output"],
                                  "Se declara `@total INT OUTPUT` y se pasa también con `OUTPUT` al ejecutar."),
                        vf("El plan de ejecución de un procedimiento almacenado se compila la primera vez que se ejecuta y luego se reutiliza.", True,
                           "Es una de las razones de su buen rendimiento."),
                        opcion("La sentencia CASE de búsqueda evalúa:",
                               ["Una sola expresión contra valores simples", "Un conjunto de expresiones booleanas", "Una subconsulta", "Un cursor"], 1,
                               "La sencilla compara una expresión de entrada; la de búsqueda usa condiciones booleanas."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S6
        {
            "titulo": "Funciones",
            "fuente": "S6",
            "objetivo": "Crear funciones para obtener datos en forma de tabla o de valores, empleando correctamente el código de funciones.",
            "contenido": r"""
## Función definida por el usuario
Es una rutina de Transact-SQL (o de Common Language Runtime, CLR) que **acepta parámetros, realiza una acción** —como un cálculo complejo— y **devuelve el resultado** de esa acción como un valor.

El valor devuelto puede ser:
- Un **valor escalar** (único).
- Una **tabla**.

SQL Server incluye además muchas funciones integradas del sistema. Las de usuario se pueden construir consultando tablas de la base de datos y combinando funciones del sistema u otras funciones de usuario.

### Para qué se usan
Se crea una rutina reutilizable que se puede emplear:
- En instrucciones Transact-SQL como `SELECT`.
- En las aplicaciones que llaman a la función.
- En la definición de otra función definida por el usuario.
- Para definir una columna en una tabla.
- Para reemplazar un procedimiento almacenado.

## Función de valor escalar
Al crearla se debe indicar el tipo de valor que devuelve (`RETURNS`).
```sql
CREATE FUNCTION dbo.fn_PrecioConDescuento (@pvp DECIMAL(8,2))
RETURNS DECIMAL(8,2)
AS
BEGIN
    RETURN @pvp * 0.90;
END
GO

SELECT nomArticulo, dbo.fn_PrecioConDescuento(pvp) AS pvpConDescuento
FROM Articulos;
```

## Función con valor de tabla
```sql
CREATE FUNCTION dbo.fn_ArticulosDesde (@minimo DECIMAL(8,2))
RETURNS TABLE
AS
RETURN
(
    SELECT idArt, nomArticulo, pvp
    FROM Articulos
    WHERE pvp >= @minimo
);
GO

SELECT * FROM dbo.fn_ArticulosDesde(10);
```

Cuando la tabla se arma con varias sentencias, se declara una variable de tabla en el `RETURNS`:
```sql
CREATE FUNCTION dbo.fn_ListaCaros (@minimo DECIMAL(8,2))
RETURNS @resultado TABLE (idArt INT, nomArticulo VARCHAR(50))
AS
BEGIN
    INSERT INTO @resultado
    SELECT idArt, nomArticulo FROM Articulos WHERE pvp >= @minimo;
    RETURN;
END
GO
```

## Funciones frente a procedimientos almacenados
| Aspecto | Función | Procedimiento almacenado |
|---|---|---|
| Qué devuelve | Un valor escalar o una tabla | Lo que se programe (parámetros de salida, resultados) |
| Cómo se usa | Dentro de un `SELECT` | Con `EXEC` |
| Puede invocar procedimientos | No | Sí, y también funciones |
| Puede insertar datos en otra tabla | No | Sí |
| Reutilización | Su ventaja principal: se reutiliza en código | Centraliza lógica en el servidor |

Más límites a considerar: solo se pueden anidar hasta 32 funciones al momento de ejecutar, y dentro de una función solo se puede usar una variable de tabla (no una tabla temporal).
""",
            "repasos": [
                ("¿Cuántos tipos de funciones existen?", "Según la presentación, 3: funciones escalares, funciones con valor de tabla y funciones integradas."),
                ("¿Qué devuelven las funciones escalares?", "Un único valor. Al crear la función se debe indicar qué tipo de valor devuelve."),
                ("¿Cuál es la principal ventaja de una función?", "Que se puede reutilizar en código."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: funciones definidas por el usuario",
                    "descripcion": "Tipos de funciones y diferencias con los procedimientos almacenados.",
                    "preguntas": [
                        opcion("Una función escalar devuelve:",
                               ["Una tabla", "Un único valor", "Varios conjuntos de resultados", "Nada"], 1,
                               "Devuelve un solo valor, y su tipo se indica en `RETURNS`."),
                        vf("Dentro de una función se puede invocar un procedimiento almacenado.", False,
                           "Es al revés: un procedimiento puede invocar funciones, pero una función no puede ejecutar procedimientos."),
                        completar("Una función con valor de tabla declara RETURNS ______.", ["table"],
                                  "`RETURNS TABLE` para las de una sola sentencia."),
                        opcion("¿Cómo se usa normalmente una función definida por el usuario?",
                               ["Con EXEC", "Dentro de una sentencia como SELECT", "Solo en triggers", "Solo con COMMIT"], 1,
                               "Las funciones se llaman dentro de instrucciones; los procedimientos con `EXEC`."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S7
        {
            "titulo": "Disparadores (triggers)",
            "fuente": "S7",
            "objetivo": "Identificar la sintaxis de las sentencias que utilizan los triggers y elaborar código Transact-SQL con disparadores para utilizar datos recién manipulados.",
            "contenido": r"""
## Qué es un disparador
Un **disparador** (trigger) es una clase especial de procedimiento almacenado que se **ejecuta automáticamente** cuando ocurre un evento en el servidor de bases de datos.

Los disparadores DML se ejecutan cuando un usuario intenta modificar datos mediante un evento del lenguaje de manipulación de datos: instrucciones `INSERT`, `UPDATE` o `DELETE` sobre una tabla o vista.

Hay **dos tipos**:
- **Triggers DML**: responden a inserciones, modificaciones o borrados.
- **Triggers DDL**: responden a eventos como la creación de tablas.

### Sintaxis de un trigger DML
```sql
CREATE TRIGGER nombre_trigger
ON nombre_tabla
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    -- sentencias que se ejecutan cuando ocurre el evento
END
GO
```

## Las tablas temporales INSERTED y DELETED
Los triggers DML usan dos tablas especiales, **inserted** y **deleted**, que tienen la misma estructura que la tabla que disparó el trigger.

| Operación | Tabla inserted | Tabla deleted |
|---|---|---|
| `INSERT` | Los datos insertados | Vacía |
| `DELETE` | Vacía | Los datos que serán borrados |
| `UPDATE` | Los valores nuevos | Los valores anteriores |

¿Existe una tabla `updated`? **No.** Una actualización equivale a borrar (`deleted`) e insertar los valores nuevos (`inserted`). `UPDATE` es la única sentencia en la que ambas tablas tienen datos al mismo tiempo.

## Ejemplo: histórico de saldos
Cada vez que se modifica el saldo de una cuenta, se guarda un registro en una tabla de histórico.
```sql
CREATE TABLE cuentas (
    idCuenta INT PRIMARY KEY,
    saldo    DECIMAL(10,2) NOT NULL
);

CREATE TABLE historicoSaldos (
    id            INT IDENTITY(1,1) PRIMARY KEY,
    idCuenta      INT,
    saldoAnterior DECIMAL(10,2),
    saldoNuevo    DECIMAL(10,2),
    fecha         DATETIME DEFAULT GETDATE()
);
GO

CREATE TRIGGER tr_cuentas_saldo
ON cuentas
AFTER UPDATE
AS
BEGIN
    INSERT INTO historicoSaldos (idCuenta, saldoAnterior, saldoNuevo)
    SELECT d.idCuenta, d.saldo, i.saldo
    FROM deleted d JOIN inserted i ON d.idCuenta = i.idCuenta;
END
GO

-- Esta instrucción hace que el trigger se ejecute
UPDATE cuentas SET saldo = saldo + 100 WHERE idCuenta = 1;
```

> El trigger se ejecuta **aunque** la instrucción DML no haya afectado a ninguna fila. En ese caso, `inserted` y `deleted` devuelven un conjunto vacío.

## Puntos a recordar
- Un disparador se crea solo en la base de datos actual, pero puede hacer referencia a objetos de otra base de datos.
- A diferencia de las restricciones `CHECK`, pueden hacer referencia a campos de otras tablas.
- Se pueden crear varios triggers para cada evento de una misma tabla.
- Desventaja: cuestan más mantenimiento. Un esquema con muchos disparadores puede volverse frágil.
""",
            "repasos": [
                ("¿Cuántos tipos de triggers hay?", "Dos: triggers DML y triggers DDL."),
                ("¿Qué contiene la tabla inserted en una operación DELETE?", "Está vacía. Los datos borrados están en `deleted`."),
                ("¿Por qué no existe una tabla updated?", "Porque una actualización equivale a borrar (deleted) e insertar los datos nuevos (inserted)."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: triggers, inserted y deleted",
                    "descripcion": "Qué contienen las tablas especiales en cada operación.",
                    "preguntas": [
                        opcion("En un UPDATE, las tablas inserted y deleted contienen:",
                               ["inserted: valores anteriores; deleted: valores nuevos",
                                "inserted: valores nuevos; deleted: valores anteriores",
                                "Ambas están vacías",
                                "Solo existe deleted"], 1,
                               "`UPDATE` es la única operación en la que ambas tablas tienen datos."),
                        vf("En SQL Server existe una tabla temporal llamada updated.", False,
                           "No existe: la actualización reside en `deleted` e `inserted`."),
                        opcion("En una operación DELETE, la tabla inserted está:",
                               ["Con los datos borrados", "Con los datos nuevos", "Vacía", "No existe"], 2,
                               "Los datos borrados están en `deleted`."),
                        completar("Los dos tipos de triggers son los triggers DML y los triggers ______.", ["ddl"],
                                  "Los DML responden a INSERT/UPDATE/DELETE; los DDL a eventos como crear tablas."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S7 (parte 2)
        {
            "titulo": "Auditoría de bases de datos",
            "fuente": "S7",
            "objetivo": "Reconocer las técnicas y herramientas de auditoría de bases de datos para asegurar la integridad, seguridad y eficiencia de los datos y sus procesos asociados.",
            "contenido": r"""
## Auditoría con tablas y triggers
Una auditoría personalizada guarda **quién, desde dónde y cuándo** modificó los datos. Para eso se crea una **tabla de auditoría** y un **trigger** que la llena después de afectar un registro de la tabla original.

### Valores de sistema
| Función | Devuelve |
|---|---|
| `SYSTEM_USER` | El usuario de inicio de sesión del sistema |
| `HOST_NAME()` | El nombre de la estación de trabajo desde donde se conectó |

## Cómo se comportan inserted y deleted
Partimos de la tabla `Articulos`:

| idArt | nomArticulo | pvp | Cantidad |
|---|---|---|---|
| 1 | art1 | 11 | 2 |
| ... | ... | ... | ... |
| 102 | artN | 0.76 | 10 |

**Insertar**: se activa temporalmente la tabla `inserted`.
```sql
INSERT INTO Articulos (nomArticulo, pvp) VALUES ('CARPETA', 11);
```
| idArt | nomArticulo | pvp | Cantidad |
|---|---|---|---|
| 103 | CARPETA | 11 | NULL |

**Eliminar**: se activa temporalmente la tabla `deleted` con los datos borrados.
```sql
DELETE FROM Articulos WHERE idArt = 103;
```
| idArt | nomArticulo | pvp | Cantidad |
|---|---|---|---|
| 103 | CARPETA | 11 | NULL |

**Actualizar**: no se crea una tabla propia; se activan `deleted` con los datos anteriores e `inserted` con los nuevos.
```sql
UPDATE Articulos SET nomArticulo = 'APARADOR', cantidad = 2 WHERE idArt = 103;
```
`deleted` guarda `103 | CARPETA | 11 | NULL` e `inserted` guarda `103 | APARADOR | 11 | 2`.

## Tabla y triggers de auditoría
```sql
CREATE TABLE auditoriaArticulos (
    idAuditoria     INT IDENTITY(1,1) PRIMARY KEY,
    accion          VARCHAR(10),
    idArt           INT,
    nombreAnterior  VARCHAR(50),
    nombreNuevo     VARCHAR(50),
    usuario         VARCHAR(100),
    equipo          VARCHAR(100),
    fecha           DATETIME DEFAULT GETDATE()
);
GO

-- Auditar inserciones
CREATE TRIGGER tr_audit_articulos_insert
ON Articulos
AFTER INSERT
AS
BEGIN
    INSERT INTO auditoriaArticulos (accion, idArt, nombreNuevo, usuario, equipo)
    SELECT 'INSERT', idArt, nomArticulo, SYSTEM_USER, HOST_NAME()
    FROM inserted;
END
GO

-- Auditar actualizaciones: se necesitan los valores anteriores y los nuevos
CREATE TRIGGER tr_audit_articulos_update
ON Articulos
AFTER UPDATE
AS
BEGIN
    INSERT INTO auditoriaArticulos (accion, idArt, nombreAnterior, nombreNuevo, usuario, equipo)
    SELECT 'UPDATE', d.idArt, d.nomArticulo, i.nomArticulo, SYSTEM_USER, HOST_NAME()
    FROM deleted d JOIN inserted i ON d.idArt = i.idArt;
END
GO
```
Para auditar borrados se hace lo mismo con `AFTER DELETE`, leyendo los datos de `deleted`.
""",
            "repasos": [
                ("¿Qué devuelve SYSTEM_USER y qué devuelve HOST_NAME()?", "`SYSTEM_USER` devuelve el usuario de inicio de sesión; `HOST_NAME()` devuelve el nombre de la estación de trabajo."),
                ("¿Qué tablas se activan al ejecutar un UPDATE?", "`deleted` con los datos anteriores e `inserted` con los datos nuevos."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: auditoría con triggers",
                    "descripcion": "Valores de sistema y uso de inserted/deleted en auditoría.",
                    "preguntas": [
                        opcion("¿Qué valor de sistema devuelve el usuario de inicio de sesión?",
                               ["HOST_NAME()", "SYSTEM_USER", "GETDATE()", "@@ERROR"], 1,
                               "`HOST_NAME()` devuelve la estación de trabajo, no el usuario."),
                        opcion("Para registrar desde qué equipo se hizo un cambio se usa:",
                               ["SYSTEM_USER", "HOST_NAME()", "SCOPE_IDENTITY()", "ERROR_LINE()"], 1,
                               "`HOST_NAME()` es el nombre de la estación de trabajo."),
                        vf("En una auditoría de UPDATE, la tabla deleted contiene los datos anteriores y la tabla inserted los datos nuevos.", True,
                           "Por eso se hace un JOIN entre ambas para comparar antes y después."),
                        vf("Para auditar un DELETE los datos borrados se leen de la tabla inserted.", False,
                           "Los datos borrados están en `deleted`; `inserted` está vacía."),
                    ],
                }
            ],
        },
    ],
}
