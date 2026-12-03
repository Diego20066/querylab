from .helpers import completar, opcion, ordenar, vf

UNIDAD = {
    "numero": 3,
    "titulo": "Programación en transacciones",
    "descripcion": "Cursores, transacciones, manejo de excepciones e índices.",
    "temas": [
        # ------------------------------------------------------------------ S8
        {
            "titulo": "Cursores",
            "fuente": "S8",
            "objetivo": "Desarrollar código con cursores para evaluar el contenido de una consulta y resolver requerimientos que necesitan recorrer los datos de una consulta.",
            "contenido": r"""
## Qué es un cursor
Un **cursor** es una variable que permite recorrer un conjunto de resultados obtenido con una sentencia `SELECT`, **fila por fila**. Es una estructura de control para el recorrido (y posible procesamiento) de los registros del resultado de una consulta.

## Los cinco pasos
| Paso | Sentencia | Qué hace |
|---|---|---|
| 1 | `DECLARE` | Declara el cursor y la consulta que recorrerá |
| 2 | `OPEN` | Abre el cursor |
| 3 | `FETCH ... INTO` | Lee los datos de una fila y los guarda en variables |
| 4 | `CLOSE` | Cierra el cursor |
| 5 | `DEALLOCATE` | Libera los recursos del cursor |

## Valores de sistema para recorrer el cursor
`@@FETCH_STATUS` indica el resultado del último `FETCH`:
| Valor | Significado |
|---|---|
| `0` | La lectura fue correcta: hay una fila |
| `-1` | La lectura falló o ya no hay más filas |
| `-2` | La fila leída ya no existe |

Se recorre el cursor **mientras `@@FETCH_STATUS = 0`**; cuando cambia a `-1` sale del bucle.

## Plantilla
```sql
-- DECLARACIÓN DEL CURSOR
DECLARE <NOMBRE_CURSOR> CURSOR
FOR <SENTENCIA_SQL>

-- APERTURA DEL CURSOR
OPEN <NOMBRE_CURSOR>

-- LECTURA DE LA PRIMERA FILA
FETCH <NOMBRE_CURSOR> INTO <LISTA_VARIABLES>

WHILE (@@FETCH_STATUS = 0)
BEGIN
    -- aquí se procesa la fila leída

    -- LECTURA DE LA SIGUIENTE FILA
    FETCH <NOMBRE_CURSOR> INTO <LISTA_VARIABLES>
END

-- CIERRE DEL CURSOR
CLOSE <NOMBRE_CURSOR>

-- LIBERACIÓN DE LOS RECURSOS
DEALLOCATE <NOMBRE_CURSOR>
```

## Caso de estudio: grabar las notas de una matrícula
Tablas: `Estudiante(idEst, Nombres)`, `Matricula(idMat, idEst, Periodo, semes)`, `Asignatura(idAsig, nomAsig, semes)` y `Nota(idMat, idAsig, Parcial1, Parcial2)`.

Al matricular a un estudiante en un semestre hay que crear una fila en `Nota` por **cada asignatura** de ese semestre. El cursor recorre las asignaturas del semestre, una por una:

```sql
GO
CREATE PROCEDURE sp_ejemplo
    @sem INT,   -- semestre
    @mat INT    -- matrícula
AS
DECLARE @asig INT   -- id de cada asignatura

DECLARE lista_asignatura CURSOR FOR
    SELECT idAsig FROM Asignatura WHERE semes = @sem

OPEN lista_asignatura
FETCH lista_asignatura INTO @asig

WHILE @@FETCH_STATUS = 0    -- recorre el cursor hasta que el status cambia a -1
BEGIN
    INSERT INTO Nota (idMat, idAsig) VALUES (@mat, @asig)
    FETCH lista_asignatura INTO @asig
END

CLOSE lista_asignatura
DEALLOCATE lista_asignatura
GO
```

## Tipos de cursores (actividad de inicio)
SQL Server admite cuatro tipos: **forward-only** (solo hacia adelante), **static** (estático), **keyset-driven** (por conjunto de claves) y **dynamic** (dinámico).

## Desventaja
Recuperar cada fila del cursor puede provocar un retraso conocido como **network round trip**: el tiempo necesario para enviar la petición al SGBD y esperar los datos.
""",
            "repasos": [
                ("¿Cuál es la técnica de los cursores?", "Permiten tratar fila por fila el resultado de una consulta."),
                ("¿Cuál sería una desventaja de los cursores?", "Recuperar una fila del cursor puede producir un retraso, conocido como network round trip, por el tiempo de enviar la petición al SGBD y esperar los datos."),
                ("¿Cuántos tipos de cursores admite SQL Server?", "Cuatro: forward-only, static, keyset-driven y dynamic."),
            ],
            "actividades": [
                {
                    "titulo": "Práctica: ciclo de vida de un cursor",
                    "descripcion": "Los cinco pasos, @@FETCH_STATUS y la desventaja principal.",
                    "preguntas": [
                        ordenar("Ordena los pasos para trabajar con un cursor.",
                                ["DECLARE: declarar el cursor", "OPEN: abrir el cursor", "FETCH ... INTO: leer los datos de la fila",
                                 "CLOSE: cerrar el cursor", "DEALLOCATE: liberar el cursor"],
                                "Declarar, abrir, leer, cerrar y liberar."),
                        opcion("¿Qué variable del sistema se evalúa en el WHILE para recorrer un cursor?",
                               ["@@ERROR", "@@ROWCOUNT", "@@FETCH_STATUS", "@@TRANCOUNT"], 2,
                               "`@@FETCH_STATUS = 0` mientras la lectura sea correcta."),
                        completar("Mientras @@FETCH_STATUS sea ______, la última lectura del cursor fue correcta y se procesa la fila.", ["0", "cero"],
                                  "Cuando cambia a -1 se sale del bucle."),
                        opcion("¿Cuál es una desventaja de los cursores?",
                               ["No pueden leer más de una fila", "El retraso de network round trip al recuperar filas", "Solo funcionan con INSERT", "No se pueden cerrar"], 1,
                               "Es el tiempo de enviar la petición al SGBD y esperar los datos."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S9
        {
            "titulo": "Transacciones",
            "fuente": "S9",
            "objetivo": "Reconocer las sentencias que permiten trabajar con transacciones en procedimientos almacenados que incluyen generación de valores aleatorios, para la correcta ejecución de sentencias Transact-SQL.",
            "contenido": r"""
## Qué es una transacción
Una **transacción** es una unidad de trabajo compuesta por varias tareas, cuyo resultado final debe ser que se ejecuten **todas o ninguna** de ellas. Son instrucciones que ayudan a controlar la correcta ejecución de múltiples sentencias en una misma ejecución.

Si una transacción encuentra errores y debe cancelarse o revertirse, se borran todas las modificaciones de los datos.

Un sistema informático puede considerarse un **TPS** (Sistema de Procesamiento de Transacciones) si supera el **test ACID**:

| Propiedad | Significa |
|---|---|
| Atomicidad (Atomicity) | Todas las operaciones se ejecutan o ninguna |
| Consistencia (Consistency) | La base de datos pasa de un estado válido a otro estado válido |
| Aislamiento (Isolation) | Las transacciones simultáneas no se interfieren entre sí |
| Durabilidad (Durability) | Lo confirmado permanece aunque falle el sistema |

## BEGIN, COMMIT y ROLLBACK
| Sentencia | Qué hace |
|---|---|
| `BEGIN TRANSACTION` | Empieza un bloque de transacción |
| `COMMIT TRANSACTION` | Graba físicamente todo lo actuado dentro de la transacción |
| `ROLLBACK TRANSACTION` | Deshace todo lo actuado dentro de la transacción |

## Ejemplo de la clase: la tabla Herramientas
```sql
CREATE TABLE Herramientas (
    idH         INT PRIMARY KEY IDENTITY,
    des_herram  VARCHAR(30),
    stock       SMALLINT CHECK (stock >= 0)
);

INSERT INTO Herramientas VALUES ('Martillo', 4);
INSERT INTO Herramientas VALUES ('Sierra', 2);
INSERT INTO Herramientas VALUES ('Esmeril', 3);
INSERT INTO Herramientas VALUES ('Taladro', 2);
INSERT INTO Herramientas VALUES ('Destornillador', 6);
```

1. Se inicia la transacción y se ejecuta la acción, por ejemplo aumentar el stock de todas las herramientas.
2. Mientras no se confirme, los datos no se modifican físicamente.
3. Para hacer reales los cambios se confirma con `COMMIT`; para deshacerlos se usa `ROLLBACK`.

```sql
BEGIN TRANSACTION;
    UPDATE Herramientas SET stock = stock + 1;
    SELECT * FROM Herramientas;      -- dentro de la transacción ya se ven los cambios

COMMIT TRANSACTION;                  -- confirma
-- ROLLBACK TRANSACTION;             -- o bien: deshace
```

> Un error de restricción (por ejemplo, dejar `stock` en negativo por el `CHECK`) cancela esa sentencia, pero la transacción sigue abierta. Por eso se combina con `TRY ... CATCH`, que se ve en el siguiente tema.

## Cuándo se producen errores en las transacciones
Por índices, datos inválidos o reglas de validación, cortes fortuitos de energía, errores de hardware o de transferencia de información.
""",
            "repasos": [
                ("¿Cuándo se producen errores en las transacciones?", "Por errores de índices, datos inválidos o reglas de validación, cortes fortuitos de energía, errores de hardware o de transferencia de información."),
                ("¿Qué debe superar un sistema para considerarse un TPS?", "El test ACID."),
                ("¿Qué hace COMMIT y qué hace ROLLBACK?", "`COMMIT` graba físicamente todo lo actuado dentro de la transacción; `ROLLBACK` lo deshace."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: transacciones y ACID",
                    "descripcion": "BEGIN, COMMIT, ROLLBACK y el test ACID.",
                    "preguntas": [
                        opcion("ACID corresponde a:",
                               ["Atomicidad, Consistencia, Aislamiento y Durabilidad",
                                "Acceso, Control, Integridad y Datos",
                                "Atomicidad, Concurrencia, Integridad y Disponibilidad",
                                "Almacenamiento, Consulta, Índices y Datos"], 0,
                               "Es el test que debe superar un sistema para ser considerado TPS."),
                        opcion("¿Qué sentencia deshace todo lo actuado dentro de la transacción?",
                               ["COMMIT TRANSACTION", "BEGIN TRANSACTION", "ROLLBACK TRANSACTION", "END TRANSACTION"], 2,
                               "`ROLLBACK` revierte; `COMMIT` confirma."),
                        vf("Mientras no se ejecute COMMIT, los cambios de la transacción no quedan grabados físicamente.", True,
                           "Por eso se puede deshacer con ROLLBACK."),
                        completar("Una transacción se inicia con BEGIN ______.", ["transaction", "tran"],
                                  "`BEGIN TRANSACTION` (o `BEGIN TRAN`)."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S10
        {
            "titulo": "Manejo de excepciones",
            "fuente": "S10",
            "objetivo": "Utilizar las sentencias que permiten trabajar con transacciones y excepciones de errores mediante código T-SQL en procedimientos almacenados, para que la ejecución no se vea afectada por errores.",
            "contenido": r"""
## Por qué manejar errores
El manejo de errores en SQL Server da control sobre el código Transact-SQL. Cuando algo sale mal, hay oportunidad de hacer algo al respecto y, probablemente, de volver a intentarlo.

Una **excepción** es la indicación de que se produjo un error en el programa: ocurre cuando la ejecución no termina correctamente, sino de manera excepcional por una situación inesperada.

## BEGIN TRY ... BEGIN CATCH
- El bloque `TRY` contiene las instrucciones que se intentan ejecutar. Si durante esa ejecución se produce un error, el control **pasa al bloque `CATCH`**.
- El bloque `CATCH` presenta mensajes o ejecuta sentencias para identificar el error y dar por terminadas las instrucciones.
- Cada bloque empieza con `BEGIN` y termina con `END`.
- Los bloques de transacciones y de captura de errores pueden actuar juntos.

```sql
BEGIN TRY
    { sql_statement | statement_block }
END TRY
BEGIN CATCH
    [ { sql_statement | statement_block } ]
END CATCH
```

## Funciones para los mensajes de error
Se pueden usar dentro del bloque `CATCH`:
| Función | Devuelve |
|---|---|
| `ERROR_NUMBER()` | El número de error |
| `ERROR_SEVERITY()` | La severidad del error |
| `ERROR_STATE()` | El estado del error |
| `ERROR_PROCEDURE()` | El nombre del procedimiento almacenado que provocó el error |
| `ERROR_LINE()` | El número de línea en que se produjo el error |
| `ERROR_MESSAGE()` | El mensaje de error |

## Caso: división para cero
```sql
CREATE PROCEDURE sp_prueba
    @dividendo INT,
    @divisor   INT
AS
BEGIN
    BEGIN TRY
        DECLARE @resultado REAL = 0
        SET @resultado = @dividendo / @divisor
        SELECT @resultado
    END TRY
    BEGIN CATCH
        SELECT ERROR_MESSAGE()
    END CATCH
END
GO

EXEC sp_prueba 10, 0;   -- induce un error: el control pasa al CATCH y muestra el mensaje
```

## Transacciones con captura de errores
```sql
BEGIN TRY
    BEGIN TRANSACTION;
        UPDATE Herramientas SET stock = stock - 3 WHERE des_herram = 'Sierra';
        -- si el CHECK (stock >= 0) falla, salta al CATCH
    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0
        ROLLBACK TRANSACTION;
    SELECT ERROR_NUMBER() AS Numero, ERROR_MESSAGE() AS Mensaje;
END CATCH
```

## @@TRANCOUNT
Es un **contador de transacciones**: un `BEGIN TRANSACTION` lo incrementa en 1. Se puede utilizar para dar por asentada toda la transacción o para deshacerla.

> Precisión: `COMMIT` lo disminuye en 1, mientras que `ROLLBACK` deshace todo y lo deja en 0. La presentación agrupa ambos al decir que "lo disminuyen".

## Lo que TRY ... CATCH NO detecta
- Advertencias o mensajes informativos con gravedad **10 o inferior**.
- **Atenciones**, como solicitudes de interrupción de clientes o conexiones de cliente interrumpidas.
- Cuando el administrador del sistema finaliza la sesión con la instrucción **`KILL`** (no con `UPDATE`).
""",
            "repasos": [
                ("¿Qué es el @@TRANCOUNT?", "Un contador de transacciones: un BEGIN lo incrementa en 1 y se puede utilizar para dar por asentada toda la transacción o para deshacerla."),
                ("¿Qué pasa cuando hay un error dentro del bloque TRY?", "El control pasa al bloque CATCH, donde se pueden mostrar mensajes o ejecutar sentencias para identificar el error."),
            ],
            "actividades": [
                {
                    "titulo": "Verdadero o falso: TRY ... CATCH",
                    "descripcion": "Qué errores no detecta TRY...CATCH y cómo se leen los datos del error.",
                    "preguntas": [
                        vf("Las construcciones TRY…CATCH no detectan advertencias ni mensajes informativos con gravedad 10 o inferior.", True,
                           "Esas advertencias no pasan al bloque CATCH."),
                        vf("Las construcciones TRY…CATCH no detectan atenciones, como solicitudes de interrupción de clientes o conexiones de cliente interrumpidas.", True,
                           "Son las llamadas atenciones."),
                        vf("Las construcciones TRY…CATCH no detectan cuando el administrador del sistema finaliza la sesión mediante la instrucción UPDATE.", False,
                           "La instrucción que finaliza una sesión es `KILL`, no `UPDATE`."),
                        opcion("¿Qué función devuelve el texto del error dentro del bloque CATCH?",
                               ["ERROR_NUMBER()", "ERROR_MESSAGE()", "ERROR_LINE()", "ERROR_STATE()"], 1,
                               "`ERROR_NUMBER` devuelve el número y `ERROR_LINE` la línea."),
                        completar("Un BEGIN TRANSACTION incrementa en 1 el contador @@______.", ["trancount"],
                                  "Es el contador de transacciones abiertas."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S11
        {
            "titulo": "Índices",
            "fuente": "S11",
            "objetivo": "Emplear índices mediante el lenguaje de definición de datos para mejorar la recuperación de información y validar ingresos duplicados.",
            "contenido": r"""
## Creación de un índice con DDL
`CREATE INDEX` crea un índice relacional en una tabla o vista. Puede crearse antes de que la tabla tenga datos, y también sobre objetos de otra base de datos si se usa el nombre completo.

Un índice puede crearse con la sentencia `CREATE INDEX` o desde el cuadro de diálogo New Index de SQL Server Management Studio. Al crearlo se define:
1. El tipo de índice.
2. La lista de columnas que participan.
3. Las opciones del índice (como `FILLFACTOR` o ordenar en `TEMPDB`).
4. La unicidad de los valores de la clave.
5. El nombre de la tabla.
6. El grupo de archivos y la ubicación.
7. El nombre del índice.

### Sintaxis
```sql
CREATE [ UNIQUE ] [ CLUSTERED | NONCLUSTERED ]
INDEX nombre_indice
ON <objeto> ( nombre_columna [ ASC | DESC ] [ ,...n ] )
[ WITH <opciones_del_indice> [ ,...n ] ]
[ ON { nombre_grupo_archivos | "default" } ]
```

## Los tipos de índice
### UNIQUE
Un índice único **no permite que dos filas tengan el mismo valor de clave**.
- No se puede crear sobre columnas que ya contienen valores duplicados: primero hay que quitarlos.
- Las columnas de un índice único se deben establecer en `NOT NULL`.

### CLUSTERED (clúster)
- El orden lógico de los valores de clave determina el **orden físico** de las filas de la tabla.
- Su nivel inferior (hoja) contiene las **filas de datos reales** de la tabla.
- Una tabla o vista permite **un solo** índice clúster.
- Se crea antes que los no clúster: al crear un clúster, los no clúster existentes se regeneran.

### NONCLUSTERED (no clúster)
- Especifica la ordenación lógica de una tabla, pero el orden físico de las filas es **independiente** del orden del índice.
- Es el valor **predeterminado**: si no se especifica `CLUSTERED`, se crea un índice no clúster.
- Cada tabla puede tener hasta **999** índices no clúster, sin importar cómo se creen.
- En las vistas indizadas, solo se pueden crear índices no clúster en una vista que ya tenga definido un índice clúster único.

Las restricciones también crean índices de forma implícita: `PRIMARY KEY` crea por defecto uno clúster y `UNIQUE` uno no clúster. Los índices también se pueden crear de forma explícita con `CREATE INDEX`.

## Ejemplos
```sql
-- Evita nombres de cargo duplicados
CREATE UNIQUE INDEX ix_Cargo_nombre
ON Cargo (nomCargo);

-- Acelera las búsquedas por nombre de empleado
CREATE NONCLUSTERED INDEX ix_Empleado_nombre
ON Empleado (nomEmpleado ASC);

-- En una tabla sin clave primaria, un índice clúster ordena físicamente las filas
CREATE TABLE Pieza (codigo INT NOT NULL, nombre VARCHAR(40));
CREATE CLUSTERED INDEX ix_Pieza_codigo ON Pieza (codigo);
```

## Para qué sirven
- **Restringir datos duplicados**, con índices `UNIQUE`.
- **Mejorar el rendimiento** de las consultas que buscan, filtran u ordenan por las columnas indizadas.
""",
            "repasos": [
                ("¿Cuántos índices no clúster se puede tener en una tabla?", "Hasta 999 índices no clúster, independientemente de cómo se creen."),
                ("¿Cuántos índices clúster permite una tabla?", "Uno solo."),
                ("¿Qué pasa si no se especifica el tipo de índice en CREATE INDEX?", "Se crea un índice no clúster (NONCLUSTERED es el valor predeterminado)."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: índices",
                    "descripcion": "Tipos de índice, límites y sintaxis de CREATE INDEX.",
                    "preguntas": [
                        opcion("¿Cuántos índices clúster puede tener una tabla?",
                               ["Uno", "Dos", "Hasta 999", "Ninguno"], 0,
                               "El orden físico de las filas solo puede ser uno."),
                        opcion("¿Cuántos índices no clúster admite como máximo una tabla?",
                               ["1", "16", "999", "Ilimitados"], 2,
                               "Hasta 999, independientemente de cómo se creen."),
                        vf("No se puede crear un índice UNIQUE sobre columnas que ya contienen valores duplicados.", True,
                           "Antes hay que quitar los duplicados."),
                        opcion("Si en CREATE INDEX no se especifica el tipo, el índice creado es:",
                               ["CLUSTERED", "NONCLUSTERED", "UNIQUE CLUSTERED", "Se produce un error"], 1,
                               "`NONCLUSTERED` es el valor predeterminado."),
                        ordenar("Ordena los elementos de la sentencia CREATE INDEX tal como se escriben.",
                                ["CREATE [UNIQUE]", "[CLUSTERED | NONCLUSTERED]", "INDEX nombre_indice", "ON tabla (columnas)",
                                 "WITH (opciones)", "ON grupo_de_archivos"],
                                "Sigue el orden de la sintaxis vista en clase."),
                    ],
                }
            ],
        },
    ],
}
