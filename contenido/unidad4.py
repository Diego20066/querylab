from .helpers import completar, opcion, ordenar, vf

UNIDAD = {
    "numero": 4,
    "titulo": "Programación y seguridad",
    "descripcion": "Identidad de registros nuevos, tablas temporales, EXISTS, parámetros de salida y seguridad: usuarios, permisos y encriptación.",
    "temas": [
        # ------------------------------------------------------------------ S12
        {
            "titulo": "Transacciones y desencadenadores",
            "fuente": "S12",
            "objetivo": "Aplicar sentencias de transacciones para validar la correcta manipulación de varias tablas en una sola ejecución.",
            "contenido": r"""
## Obtener el ID de un registro recién grabado
Para que funcione, el campo `id` debe ser clave principal (SQL Server) o índice (MySQL) y ser autonumérico (`IDENTITY` / auto-increment).

Para obtener el ID generado por la última inserción hay tres opciones:

| Opción | Qué devuelve |
|---|---|
| `@@IDENTITY` | El último ID generado en **cualquier tabla de la sesión activa, en todos los ámbitos**. Cuidado: al ser independiente del ámbito, podría devolver el valor generado por un trigger en vez de el de la sentencia ejecutada |
| `SCOPE_IDENTITY()` | El último ID generado para cualquier tabla de la sesión activa y **en el ámbito actual**. Es la que más se utiliza |
| `IDENT_CURRENT('tabla')` | El último ID generado para esa tabla, **en cualquier sesión y cualquier ámbito**. Sirve para consultar el de una tabla distinta de la que se usó en la inserción |

```sql
INSERT INTO Facturas (cliente) VALUES ('Ana Pérez');
SELECT SCOPE_IDENTITY() AS ultimoId;
```

## Objetos temporales
### Tablas temporales locales
Se crean en la base de datos `tempdb`. El prefijo **`#`** indica que es una tabla temporal local, distinta de las creadas por otros procedimientos o procesos. Si se intenta crear una vista, una función o un trigger sobre una tabla temporal local, se produce un error.
```sql
SELECT idArt, nomArticulo, pvp
INTO #articulosCaros
FROM Articulos
WHERE pvp > 10;

SELECT * FROM #articulosCaros;
```

### Tablas temporales globales
Se escriben con doble **`##`** y se puede acceder a ellas desde otras sesiones. No es una opción segura y consume muchos recursos: no se recomienda usarla, pero conviene conocerla para corregirla si alguien la usa.
```sql
CREATE TABLE ##temporalGlobal (id INT, dato VARCHAR(30));
```

### Variables de tabla
Se pueden usar en lugar de las tablas temporales locales y globales. Son más fáciles de manejar y gastan menos recursos.
```sql
DECLARE @lista TABLE (id INT, nombre VARCHAR(30));
INSERT INTO @lista VALUES (1, 'Lápiz'), (2, 'Cuaderno');
SELECT * FROM @lista;
```

| | Tabla temporal local | Variable de tabla |
|---|---|---|
| Prefijo | `#` | `@` |
| Índices | Sí se pueden crear | No |
| Dentro de una función | No | Sí, es la única opción |

### Parámetros de valor de tabla
Permiten enviar un conjunto de filas a un procedimiento almacenado.
```sql
CREATE TABLE Producto (idProd INT IDENTITY(1,1) PRIMARY KEY, nombre VARCHAR(50), precio DECIMAL(8,2));
GO

CREATE TYPE tipoProducto AS TABLE (nombre VARCHAR(50), precio DECIMAL(8,2));
GO

CREATE PROCEDURE usp_CargarProductos
    @lista tipoProducto READONLY
AS
BEGIN
    INSERT INTO Producto (nombre, precio)
    SELECT nombre, precio FROM @lista;
END
GO

DECLARE @datos tipoProducto;
INSERT INTO @datos VALUES ('Lápiz', 0.30), ('Cuaderno', 1.50);
EXEC usp_CargarProductos @datos;
SELECT * FROM Producto;
```

## EXISTS y NOT EXISTS
Determinan si hay o no datos en una subconsulta. Es un **test de existencia**: no devuelve registros, y SQL Server deja de recuperar en cuanto un registro cumple el `WHERE` de la subconsulta. Si la consulta interna arroja alguna fila, la consulta externa procede.

```sql
SELECT "columna1"
FROM "tabla1"
WHERE EXISTS
    (SELECT *
     FROM "tabla2"
     WHERE "condición");
```

Ejemplo con subconsulta correlacionada: clientes que compraron el artículo "lapiz".
```sql
SELECT cliente, numero
FROM facturas AS f
WHERE EXISTS
    (SELECT *
     FROM Detalles AS d
     WHERE f.numero = d.numerofactura
       AND d.articulo = 'lapiz');
```

## Captura de errores como parámetro de salida
Un caso completo: registrar una factura y su detalle en una sola transacción, devolviendo un mensaje al que llama.
```sql
CREATE PROCEDURE usp_RegistrarFactura
    @cliente  VARCHAR(50),
    @articulo VARCHAR(30),
    @cantidad INT,
    @mensaje  VARCHAR(200) OUTPUT
AS
BEGIN
    DECLARE @numero INT;
    BEGIN TRY
        BEGIN TRANSACTION;
            INSERT INTO Facturas (cliente) VALUES (@cliente);
            SET @numero = SCOPE_IDENTITY();                 -- ID de la factura recién grabada
            INSERT INTO Detalles (numerofactura, articulo, cantidad)
            VALUES (@numero, @articulo, @cantidad);
        COMMIT TRANSACTION;
        SET @mensaje = 'Factura registrada';
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        SET @mensaje = ERROR_MESSAGE();                     -- el error sale como parámetro de salida
    END CATCH
END
GO

DECLARE @resultado VARCHAR(200);
EXEC usp_RegistrarFactura 'Ana Pérez', 'lapiz', 3, @resultado OUTPUT;
SELECT @resultado AS Mensaje;
```
""",
            "repasos": [
                ("¿Cuál es la función que más se utiliza para obtener el último ID generado y por qué?", "`SCOPE_IDENTITY()`: devuelve el último ID de la sesión activa en el ámbito actual, por lo que no se confunde con IDs generados por triggers."),
                ("¿Qué prefijo llevan las tablas temporales locales, las globales y las variables de tabla?", "`#` las locales, `##` las globales y `@` las variables de tabla."),
                ("¿Qué hace el operador EXISTS?", "Comprueba si la subconsulta devuelve alguna fila. Si la devuelve, la consulta externa procede; si no, no devuelve nada."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: IDs, temporales y EXISTS",
                    "descripcion": "Funciones de identidad, tipos de tablas temporales y la sintaxis de EXISTS.",
                    "preguntas": [
                        opcion("¿Qué función devuelve el último ID generado en la sesión activa y en el ámbito actual?",
                               ["@@IDENTITY", "SCOPE_IDENTITY()", "IDENT_CURRENT('tabla')", "ERROR_NUMBER()"], 1,
                               "Es la más utilizada."),
                        opcion("¿Por qué @@IDENTITY puede devolver el ID generado por un trigger y no el de la sentencia ejecutada?",
                               ["Porque solo funciona dentro de triggers", "Porque es independiente del ámbito", "Porque lee el ID de otra sesión", "Porque no se puede usar con IDENTITY"], 1,
                               "`@@IDENTITY` abarca todos los ámbitos de la sesión."),
                        completar("Las tablas temporales globales se escriben con el prefijo ______.", ["##"],
                                  "Las locales usan `#`."),
                        vf("Dentro de una función solo se puede usar una variable de tabla, no una tabla temporal local.", True,
                           "Si necesitas índices, usa una temporal local, pero fuera de funciones."),
                        ordenar("Ordena las partes de una consulta con EXISTS.",
                                ["SELECT columna", "FROM tabla1", "WHERE EXISTS (", "SELECT *", "FROM tabla2", "WHERE condición )"],
                                "`SELECT ... FROM ... WHERE EXISTS (SELECT * FROM ... WHERE condición)`."),
                    ],
                }
            ],
        },
        # ------------------------------------------------------------------ S14
        {
            "titulo": "Seguridad en bases de datos",
            "fuente": "S14",
            "objetivo": "Identificar los códigos para aplicar seguridad, reconocer los beneficios y perjuicios de no aplicar ningún control y emplear código Transact-SQL para conceder, denegar y revocar permisos de objetos a los usuarios creados.",
            "contenido": r"""
## Autenticación e inicios de sesión
Para acceder a una base de datos primero se **autentica** al usuario con un **inicio de sesión** (login). Cuando se inicia sesión, la información queda en una tabla llamada `syslogins`, que se almacena en la base de datos **`master`**.

La cadena de seguridad es: **inicio de sesión → usuario de base de datos → permisos**.

## Roles de SQL Server
Un **rol** agrupa un conjunto de permisos y facilita la administración de la seguridad. Son como los grupos del sistema operativo Windows.

### Roles fijos de servidor
- Un inicio de sesión puede pertenecer a cero o más roles de servidor.
- Son **fijos**: no se pueden modificar sus permisos, no se pueden eliminar y no se pueden añadir nuevos roles de servidor.

### Roles de base de datos
Se aplican a toda la base de datos en lo que respecta a su ámbito de permisos.

### Roles definidos por el usuario
- Agrupan un conjunto de permisos y **no tienen permisos predefinidos**.
- Los pueden gestionar `sysadmin`, el propietario de la base de datos, `db_owner` y `db_securityadmin`.
- Pueden ser roles estándar o roles de aplicación.
- Sus permisos se personalizan con `GRANT`, `DENY` y `REVOKE`.

## Usuarios mediante código
Un **usuario** es una entidad de seguridad de la base de datos. Un inicio de sesión debe estar asignado a un usuario de la base de datos; puede asignarse a bases diferentes como usuarios diferentes, pero **solo como un usuario en cada base de datos**.

```sql
-- 1. Crear el inicio de sesión (nivel servidor)
CREATE LOGIN Consultor WITH PASSWORD = 'Cl@ve_Segura_123';

-- 2. Crear el usuario en la base de datos
USE BD_Ejemplo3;
CREATE USER Consultor FOR LOGIN Consultor;
```

## Permisos: GRANT, DENY y REVOKE
| Sentencia | Qué hace |
|---|---|
| `GRANT` | **Concede** permisos sobre un elemento protegible a una entidad de seguridad |
| `DENY` | **Deniega** un permiso y evita que la entidad herede permisos por su pertenencia a grupos o roles |
| `REVOKE` | **Quita** un permiso concedido o denegado previamente |

Forma general: `GRANT <permiso> ON <objeto> TO <usuario, inicio de sesión o grupo>`

```sql
USE BD_Ejemplo3;

-- Conceder SELECT sobre una tabla específica
GRANT SELECT ON OBJECT::Labor TO Consultor;
GO

-- Denegar la eliminación
DENY DELETE ON OBJECT::Labor TO Consultor;
GO

-- Quitar el permiso concedido
REVOKE SELECT ON OBJECT::Labor FROM Consultor;
GO
```

El procedimiento almacenado del sistema **`sp_helprotect`** informa de los permisos sobre un elemento protegible en el nivel de base de datos.

> Si el usuario `guest` (invitado) de una base de datos está habilitado, un inicio de sesión que no esté asignado a un usuario de esa base puede entrar como `guest`.

## Encriptación de datos
| Pregunta | Respuesta |
|---|---|
| ¿Para qué? | Evitar el acceso a datos sensibles y el robo de copias de seguridad |
| ¿Qué técnicas? | Encriptación a nivel de columna y encriptación transparente |
| ¿Cuál es el coste? | Mayor sobrecarga, que puede afectar el rendimiento, y la necesidad de una estrategia para definir y mantener claves y certificados |
""",
            "repasos": [
                ("¿En qué base de datos se almacena la tabla syslogins?", "En la base de datos `master`."),
                ("¿En una base de datos se puede ingresar como usuario invitado?", "Sí: si el usuario invitado está habilitado, un inicio de sesión que no esté asignado a un usuario de la base puede entrar como invitado."),
                ("¿Qué procedimiento almacenado informa si un elemento está protegido?", "`sp_helprotect`: informa de los permisos sobre un elemento protegible en el nivel de base de datos."),
            ],
            "actividades": [
                {
                    "titulo": "Quiz: seguridad, roles y permisos",
                    "descripcion": "GRANT, DENY, REVOKE, roles y syslogins.",
                    "preguntas": [
                        opcion("La tabla syslogins se almacena en la base de datos:",
                               ["master", "model", "msdb", "tempdb"], 0,
                               "Es la base de datos del sistema que guarda los inicios de sesión."),
                        opcion("¿Qué sentencia quita un permiso concedido o denegado previamente?",
                               ["GRANT", "DENY", "REVOKE", "DROP"], 2,
                               "`REVOKE` lo deja sin concederse ni denegarse."),
                        opcion("¿Qué sentencia evita que un usuario herede un permiso por pertenecer a un rol?",
                               ["GRANT", "DENY", "REVOKE", "ALTER"], 1,
                               "`DENY` tiene prioridad sobre los permisos heredados."),
                        completar("El procedimiento almacenado del sistema ______ informa de los permisos sobre un elemento protegible.", ["sp_helprotect"],
                                  "Trabaja en el nivel de base de datos."),
                        vf("Los roles fijos de servidor se pueden modificar y eliminar.", False,
                           "Son fijos: no se modifican sus permisos, no se eliminan y no se añaden nuevos."),
                    ],
                }
            ],
        },
    ],
}
