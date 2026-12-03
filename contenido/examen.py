"""Banco del simulador del examen de Administración de Base de Datos.

Son las preguntas del examen de la materia, transcritas de las capturas que entregó
el docente. Cada pregunta puede llevar un `contexto` (el diagrama o los códigos que
hay que analizar) que se muestra antes del enunciado.
"""


def p(numero, enunciado, opciones, correcta, explicacion, contexto=""):
    return {"numero": numero, "tipo": "opcion", "contexto": contexto.strip(),
            "enunciado": enunciado, "opciones": opciones, "respuesta": correcta,
            "explicacion": explicacion, "puntos": 1}


# ---------------------------------------------------------------- diagramas del examen
DIAG_TELEFONOS = """
### Diagrama
| Tabla | Columnas |
|---|---|
| CLIENTE | idCliente, codigo, nombres, cedula, telefono, fecha_nac, genero |
| VENTA | idVenta, idCliente, fecha_registro, subtotal, iva, dscto, total |
| VENTADETALLE | idVentaDetalle, idVenta, idTelefono, cant, precio, subtotal |
| TELEFONO | idTelefono, idModelo, imei, descripcion, anio, precio |
| MODELO | idModelo, idMarca, nombre |
| MARCA | idMarca, nombre, estado |
"""

DIAG_PELICULAS = """
### Diagrama
| Tabla | Columnas |
|---|---|
| PELICULA | idPelicula, idGenero, nombre, sinopsis, precio, duracion, fecha_estreno, director |
| GENERO | idGenero, nombre |
| VENTADETALLE | idVentaDetalle, idVenta, idPelicula, cant, precio, subtotal |
| VENTA | idVenta, idCliente, fecha_registro, subtotal, iva, dscto, total |
| CLIENTE | idCliente, codigo, nombres, cedula, telefono, fecha_nac, sexo |
"""

DIAG_COMIDAS = """
### Diagrama
| Tabla | Columnas |
|---|---|
| COMIDA | idComida, idTipo, nombre, precio |
| TIPO | idTipo, nombre |
| VENTADETALLE | idVentaDetalle, idVenta, idComida, cant, precio, subtotal |
| VENTA | idVenta, idComedor, idCliente, fecha_registro, subtotal, iva, dscto, total |
| COMEDOR | idComedor, codigo, nombre, ruc, telefono, direccion |
| CLIENTE | idCliente, codigo, nombres, cedula, telefono, fecha_nac, genero |
"""

EXAMEN = [
    p(1, "Para seleccionar registros con valores nulos en la cláusula WHERE se utiliza la palabra reservada ______.",
      ["LIKE", "IS NOT NULL", "IS NULL", "IN"], 2,
      "El valor nulo no se compara con `=`: se pregunta por él con `IS NULL`."),

    p(2, "Un NULL (valor nulo) significa:",
      ["Un valor igual a una cadena vacía", "Un valor igual a cero", "Un valor duplicado",
       "Ausencia de valor para una determinada columna"], 3,
      "No es un cero ni una cadena vacía: es la ausencia de valor en esa columna."),

    p(3, "¿Cuál de los siguientes enunciados es el correcto de acuerdo a la funcionalidad de los siguientes códigos?",
      ["Ningún código funciona", "Solo el código 2 funciona", "Solo el código 1 funciona", "Ambos códigos funcionan"], 1,
      "En el código 1 está mal la asignación de variables con SELECT: `SELECT @IDCLIENTE, @EDAD = IDCLIENTE, DATEDIFF(...)` no asigna las dos variables, hay que escribir `SELECT @IDCLIENTE = IDCLIENTE, @EDAD = DATEDIFF(...)`.",
      contexto=DIAG_PELICULAS + """
Se desea crear un procedimiento almacenado con cursor para otorgar un descuento en las ventas de los clientes;
debe aplicar el uso de transacciones y manejo de excepciones. Se debe tomar en cuenta lo siguiente:

1. Si el cliente no existe entonces no debe realizar ningún proceso.
2. Si la edad del cliente está entre un rango de 20 a 40 se le otorga un descuento del 30%, caso contrario 15%.
3. Solo debe tomar en cuenta las ventas del año actual.

### Código 1
```sql
CREATE OR ALTER PROCEDURE SP_DESCUENTOS
@CEDULA VARCHAR(10)
AS
BEGIN TRY
    BEGIN TRANSACTION
        DECLARE @IDCLIENTE INT, @EDAD INT
        SELECT @IDCLIENTE, @EDAD = IDCLIENTE, DATEDIFF(YEAR, FECHA_NAC, GETDATE()) FROM CLIENTE WHERE CEDULA = @CEDULA
        IF @IDCLIENTE IS NOT NULL
        BEGIN
            DECLARE @IDVENTA INT
            DECLARE @DESCUENTO REAL = 0.15
            IF @EDAD BETWEEN 20 AND 40
                SET @DESCUENTO = 0.30
            DECLARE CURSOR_VENTA CURSOR FOR SELECT IDVENTA FROM VENTA WHERE YEAR(FECHA_REGISTRO) = 2023 AND IDCLIENTE = @IDCLIENTE
            OPEN CURSOR_VENTA
            FETCH CURSOR_VENTA INTO @IDVENTA
            WHILE @@FETCH_STATUS = 0
            BEGIN
                UPDATE VENTA SET DESCUENTO += TOTAL * @DESCUENTO, TOTAL -= TOTAL * @DESCUENTO
                    WHERE IDVENTA = @IDVENTA
                FETCH NEXT FROM CURSOR_VENTA INTO @IDVENTA
            END
            CLOSE CURSOR_VENTA
            DEALLOCATE CURSOR_VENTA
        END
    COMMIT TRANSACTION
END TRY
BEGIN CATCH
    ROLLBACK TRANSACTION
    SELECT ERROR_MESSAGE()
END CATCH
```

### Código 2
```sql
CREATE PROC SP_DESCUENTOS
@CEDULA VARCHAR(10)
AS
BEGIN TRY
    BEGIN TRANSACTION
        DECLARE @IDCLIENTE INT, @EDAD INT = 0
        SELECT @IDCLIENTE = IDCLIENTE FROM CLIENTE WHERE CEDULA = @CEDULA
        SELECT @EDAD = YEAR(FECHA_NAC) - YEAR(GETDATE()) FROM CLIENTE WHERE CEDULA = @CEDULA
        IF @IDCLIENTE IS NOT NULL
        BEGIN
            DECLARE @IDVENTA INT
            DECLARE @DESCUENTO REAL
            DECLARE CURSOR_VENTA CURSOR FOR SELECT V.IDVENTA, CASE WHEN @EDAD BETWEEN 20 AND 40 THEN V.TOTAL * 0.30 ELSE V.TOTAL * 0.15 END
                FROM VENTA V WHERE YEAR(V.FECHA_REGISTRO) = 2023 AND V.IDCLIENTE = @IDCLIENTE
            OPEN CURSOR_VENTA
            FETCH CURSOR_VENTA INTO @IDVENTA, @DESCUENTO
            WHILE @@FETCH_STATUS = 0
            BEGIN
                UPDATE VENTA SET DESCUENTO += @DESCUENTO, TOTAL -= @DESCUENTO WHERE IDVENTA = @IDVENTA
                FETCH CURSOR_VENTA INTO @IDVENTA, @DESCUENTO
            END
            CLOSE CURSOR_VENTA
            DEALLOCATE CURSOR_VENTA
        END
    COMMIT TRANSACTION
END TRY
BEGIN CATCH
    ROLLBACK TRANSACTION
    SELECT ERROR_MESSAGE()
END CATCH
```
"""),

    p(4, "______ devuelve el número de error.",
      ["ERROR_SEVERITY()", "ERROR_LINE()", "ERROR_STATE()", "ERROR_NUMBER()"], 3,
      "`ERROR_NUMBER()` devuelve el número; `ERROR_LINE()` la línea y `ERROR_MESSAGE()` el texto."),

    p(5, "Un query con una cláusula HAVING debe tener obligatoriamente una cláusula ______.",
      ["GROUP BY", "ORDER BY", "JOIN", "WHERE"], 0,
      "`HAVING` filtra grupos, así que necesita el `GROUP BY` que los forma."),

    p(6, "Los índices Nonclustered se pueden crear de forma implícita con las restricciones ______, o de forma explícita con CREATE INDEX.",
      ["Identity y Default", "Primary Key y Unique", "Foreign Key y Not Null", "Check y Default"], 1,
      "Las restricciones de clave crean índices por detrás; las demás no."),

    p(7, "Es el que se encarga de la modificación de la estructura de los objetos de la base de datos. Incluye órdenes para modificar, borrar o definir las tablas en las que se almacenan los datos.",
      ["SQL (Lenguaje de consulta de bases de datos relacionales)", "DDL (Lenguaje de definición de datos)",
       "CONSTRAINT (Restricciones)", "DML (Lenguaje de manipulación de datos)"], 1,
      "El DDL trabaja con la estructura; el DML con los datos que hay dentro."),

    p(8, "El manejo de los errores en SQL Server nos da un control sobre el código ______.",
      ["Transact-SQL", "DDL", "HTML", "PL/SQL"], 0,
      "SQL Server programa en Transact-SQL; PL/SQL es de Oracle."),

    p(9, "Crea un índice en el que el orden lógico de los valores de clave determina el orden físico de las filas correspondientes de la tabla.",
      ["UNIQUE", "CLUSTERED", "NONCLUSTERED", "CLUSTERED y NONCLUSTERED"], 1,
      "Por eso solo puede haber un índice clúster por tabla."),

    p(10, "¿Cuáles son los valores de sistema mencionados en la Unidad 2 para la auditoría de bases de datos?",
      ["GETDATE() y NEWID()", "@@VERSION y @@SERVERNAME", "SYSTEM_USER y HOST_NAME", "CURRENT_USER y DB_NAME()"], 2,
      "`SYSTEM_USER` da el usuario de inicio de sesión y `HOST_NAME()` la estación de trabajo."),

    p(11, "Según la retroalimentación de la unidad, esta sentencia DML elimina todos los registros de la tabla, pero no borra los espacios asignados a los registros.",
      ["UPDATE", "DELETE", "DROP", "TRUNCATE"], 1,
      "`DELETE` borra las filas pero no libera el espacio asignado."),

    p(12, "El nivel inferior, u hoja, de un índice clúster contiene ______.",
      ["los índices no clúster de la tabla", "solo los nombres de las columnas",
       "las filas de datos reales de la tabla", "las claves foráneas de la tabla"], 2,
      "En el índice clúster la hoja es la propia tabla."),

    p(13, "Se desea modificar el tamaño de caracteres de la columna NOMBRES de la tabla CLIENTE de 100 a 200. ¿Cuál de las siguientes líneas de código es la correcta?",
      ["ALTER TABLE CLIENTE EDIT COLUMN NOMBRES VARCHAR(200)",
       "ALTER TABLE CLIENTE COLUMN NOMBRES TYPE VARCHAR(200)",
       "ALTER TABLE CLIENTE MODIFY COLUMN NOMBRES VARCHAR(200)",
       "ALTER TABLE CLIENTE ALTER COLUMN NOMBRES VARCHAR(200)"], 3,
      "En T-SQL se cambia el tipo con `ALTER COLUMN`; `MODIFY` es de otros motores."),

    p(14, "En el bloque ______ se captura el error, sea para codificar una acción o solo para presentar un mensaje.",
      ["BEGIN TRANSACTION, COMMIT TRANSACTION", "CATCH", "BEGIN, END", "TRY"], 1,
      "El `TRY` intenta ejecutar y, si algo falla, el control pasa al `CATCH`."),

    p(15, "En una ordenación ascendente, ¿en qué posición se presenta el valor NULL?",
      ["En medio del resultado", "Primero", "No se presenta", "Al final"], 1,
      "En orden ascendente los nulos aparecen primero."),

    p(16, "Son instrucciones que nos ayudan a controlar la correcta ejecución de múltiples sentencias en una misma ejecución.",
      ["Funciones", "Consultas", "Excepciones", "Transacciones"], 3,
      "Todas las tareas de la transacción se ejecutan o no se ejecuta ninguna."),

    p(17, "En el ejemplo de creación de la tabla Herramientas, a la columna stock se le aplica una restricción CHECK para que su valor sea ______.",
      ["distinto de cero", "obligatoriamente nulo", "menor a cien", "mayor o igual a cero (stock >= 0)"], 3,
      "Así la tabla nunca guarda un stock negativo."),

    p(18, "¿Cuál de los siguientes es un subtema del Tema 4: Auditoría de bases de datos?",
      ["Tipos de funciones", "Sintaxis de un trigger o disparador",
       "Procedimientos almacenados para consultas con parámetros",
       "Uso de TRIGGERS para auditoría de datos en una base"], 3,
      "La auditoría se arma con una tabla de auditoría y triggers que la llenan."),

    p(19, "¿Cuál de los siguientes enunciados es incorrecto con respecto a los procedimientos almacenados?",
      ["Se ejecuta en el servidor",
       "Encapsulan reglas de negocio fuertemente relacionadas con los datos de la base y sin interacción con el usuario",
       "Es obligatorio que estén escritos en SQL (Java, PL/SQL, Transact-SQL)",
       "Es un programa ejecutado a través de una sentencia SQL"], 2,
      "No es obligatorio: pueden estar escritos en otros lenguajes, como Java o PL/SQL."),

    p(20, "Deseo obtener todas las comidas que no hayan sido utilizadas en una venta. ¿Cuál consulta será la correcta?",
      ["SELECT C.* FROM COMIDA C LEFT JOIN VENTADETALLE D ON C.IDCOMIDA = D.IDCOMIDA WHERE D.IDCOMIDA IS NULL AND D.IDCOMIDA = 0",
       "SELECT * FROM COMIDA C WHERE C.IDCOMIDA NOT IN (SELECT IDCOMIDA FROM DETALLEVENTA)",
       "SELECT * FROM COMIDA WHERE NOT EXISTS (SELECT 1 FROM VENTADETALLE D WHERE D.IDCOMIDA = C.IDCOMIDA)",
       "SELECT S.* FROM SERVICIO S LEFT JOIN DETALLEPLANILLA DP ON S.IDSERVICIO = DP.IDSERVICIO WHERE DP.IDSERVICIO IS NULL"], 1,
      "La subconsulta con `NOT IN` devuelve las comidas cuyo id no aparece en el detalle de ventas.",
      contexto=DIAG_COMIDAS),

    p(21, "Deseo obtener el listado de teléfonos con su modelo y su marca. ¿Cuál de las siguientes funciones es la correcta?",
      ["CREATE FUNCTION F_LIST_TEL () RETURNS TABLE RETURN( SELECT * FROM TELEFONO T INNER JOIN MODELO M ON T.IDMODELO=M.IDMODELO INNER JOIN MARCA MA ON M.IDMARCA=MA.IDMARCA)",
       "CREATE FUNCTION F_LIST_TEL () RETURNS CHAR(1) AS SELECT * FROM TELEFONO T INNER JOIN MODELO M ON T.IDMODELO=M.IDMODELO INNER JOIN MARCA MA ON M.IDMARCA=MA.IDMARCA",
       "CREATE FUNCTION F_LIST_TEL () RETURNS INT AS BEGIN DECLARE @N INT SELECT @N = COUNT(*) FROM TELEFONO T INNER JOIN MODELO M ON T.IDMODELO=M.IDMODELO INNER JOIN MARCA MA ON M.IDMARCA=MA.IDMARCA END",
       "CREATE FUNCTION F_LIST_TEL AS SELECT * FROM TELEFONO T INNER JOIN MODELO M ON T.IDMODELO=M.IDMODELO INNER JOIN MARCA MA ON M.IDMARCA=MA.IDMARCA"], 0,
      "Para devolver un listado la función tiene que declarar `RETURNS TABLE` y entregar la consulta dentro de `RETURN(...)`.",
      contexto=DIAG_TELEFONOS),

    p(22, "El objetivo de aprendizaje del Tema 2 (Transacciones) es reconocer las sentencias que permiten trabajar con transacciones en el desarrollo de procedimientos almacenados que contengan generación de ______ para la correcta ejecución de sentencias de Transact-SQL.",
      ["cursores anidados", "mensajes de error", "valores aleatorios", "índices únicos"], 2,
      "En esa clase las transacciones se practican junto con `RAND()`."),

    p(23, "¿Cuál de las siguientes líneas de código contiene errores que evitan que funcione?",
      ["Línea 16", "Línea 12", "Línea 20", "Línea 14"], 0,
      "En la línea 16 el `INSERT INTO COMEDOR VALUES(` empieza con una coma y la lista de valores no coincide con las columnas de la tabla.",
      contexto=DIAG_COMIDAS + """
Se desea crear un procedimiento almacenado para crear un cliente o editar un comedor aplicando el uso de
transacciones y manejo de excepciones. Se debe tomar en cuenta lo siguiente:

1. Se debe enviar todos los parámetros a excepción del id del comedor.
2. Si el número de RUC ya existe entonces debe editar el comedor, caso contrario crearlo.
3. Si el teléfono es nulo entonces debe tomar 9999999999.

```sql
1.  CREATE PROC SP_COMEDOR
2.  @NOMBRES VARCHAR(100),
3.  @RUC VARCHAR(13),
4.  @TELEFONO VARCHAR(10),
5.  @DIRECCION VARCHAR(500),
6.  @CODIGO VARCHAR(8)
7.  AS
8.    BEGIN TRY
9.      BEGIN TRANSACTION
10.       DECLARE @IDCOMEDOR INT = NULL
11.       SELECT @IDCOMEDOR = IDCOMEDOR FROM COMEDOR WHERE RUC = @RUC
12.       IF @IDCOMEDOR IS NULL
13.       BEGIN
14.           SELECT @TELEFONO = IIF(@TELEFONO IS NULL, 9999999999, @TELEFONO)
15.           SELECT @IDCOMEDOR = ISNULL(MAX(IDCOMEDOR),0) + 1 FROM COMEDOR
16.           INSERT INTO COMEDOR VALUES(,@NOMBRES,@IDCOMEDOR,@RUC,@TELEFONO,@DIRECCION,@CODIGO)
17.       END
18.       ELSE
19.       BEGIN
20.           UPDATE COMEDOR SET NOMBRE = @NOMBRES, TELEFONO = @TELEFONO, DIRECCION = @DIRECCION, CODIGO = CODIGO WHERE RUC = @RUC
21.       END
22.     COMMIT TRANSACTION
23.   END TRY
24. BEGIN CATCH
25.   ROLLBACK TRANSACTION
26.   SELECT ERROR_MESSAGE()
27. END CATCH
```
"""),

    p(24, "Al momento de ejecutar una sentencia de eliminación (DELETE) sobre una tabla, ¿qué tabla temporal se activa con los datos borrados?",
      ["removed", "deleted", "updated", "inserted"], 1,
      "En un DELETE los datos borrados quedan en `deleted` e `inserted` está vacía."),

    p(25, "¿Cuál de los siguientes es un subtema del Tema 1: Procedimientos almacenados?",
      ["Procedimientos almacenados con parámetros de salida", "Creación de tablas de auditoría de datos",
       "Tipos de funciones", "Tablas temporales INSERTED y DELETED"], 0,
      "Los parámetros de salida se declaran con `OUTPUT`."),

    p(26, "Deseo obtener el listado del id del cliente, nombres, sexo transformado a texto (1 = hombre, 2 = mujer) y la edad del cliente. ¿Cuál de las siguientes consultas es la correcta?",
      ["SELECT IDCLIENTE, NOMBRES, CASE GENERO WHEN 1 THEN 'HOMBRE' ELSE 'MUJER' END 'SEXO', DATEDIFF(YEAR, FECHA_NAC, GETDATE()) FROM CLIENTE",
       "SELECT IDCLIENTE, NOMBRES, CASE SEXO WHEN 1 THEN 'HOMBRE' WHEN 2 THEN 'MUJER' END 'SEXO', DATEDIFF(YEAR, FECHA_NAC, GETDATE()) FROM CLIENTE",
       "SELECT IDCLIENTE, NOMBRES, CASE GENERO WHEN 1 THEN 'HOMBRE' WHEN 2 THEN 'MUJER' END CASE 'SEXO', DATEDIFF(YEAR, FECHA_NAC, GETDATE()) FROM CLIENTE",
       "SELECT C.IDCLIENTE, C.NOMBRES, 'SEXO' = CASE C.GENERO WHEN 1 THEN 'HOMBRE' WHEN 2 THEN 'MUJER' END, YEAR(GETDATE()) - YEAR(C.FECHA_NAC) FROM CLIENTE"], 0,
      "La columna del diagrama se llama GENERO, el CASE se cierra solo con `END` y en la opción con alias C falta declararlo en el FROM.",
      contexto=DIAG_TELEFONOS),

    p(27, "La palabra clave ______ permite evaluar si el valor de una columna no se encuentra en el conjunto de valores retornados por una subconsulta.",
      ["EXISTS", "ANY", "ALL", "NOT IN"], 3,
      "`IN` comprueba que el valor esté; `NOT IN` que no esté."),

    p(28, "Las funciones agregadas también son llamadas:",
      ["Funciones de índice", "Funciones de filtro", "Funciones de conjunto", "Funciones de rango"], 2,
      "Resumen una columna de resultados: SUM, AVG, COUNT, MIN y MAX."),

    p(29, "La cláusula ORDER BY ordena los registros de manera ______ por defecto.",
      ["descendente", "ascendente", "aleatoria", "alfabética inversa"], 1,
      "Para invertirlo hay que escribir `DESC`."),

    p(30, "¿Cuál de los siguientes enunciados es el correcto de acuerdo a la funcionalidad de los siguientes códigos?",
      ["Solo el código 1 funciona", "Ambos códigos funcionan", "Ningún código funciona", "Solo el código 2 funciona"], 1,
      "Ambos códigos son válidos: los dos declaran, abren, recorren, cierran y liberan el cursor correctamente.",
      contexto=DIAG_TELEFONOS + """
Se desea crear un cursor para reducir el precio de todos los teléfonos en un 40%, pero solo de aquellos que
hayan sido utilizados menos de 3 veces en una venta y que su imei empiece con una vocal.

### Código 1
```sql
DECLARE @IDTELEFONO INT
DECLARE @PRECIO REAL
DECLARE CURSOR_TELEFONO CURSOR FOR SELECT T.IDTELEFONO, T.PRECIO * 0.60 FROM TELEFONO T
    LEFT JOIN VENTADETALLE P ON P.IDTELEFONO = T.IDTELEFONO WHERE T.IMEI LIKE '[AEIOU]%'
    GROUP BY T.IDTELEFONO, T.PRECIO HAVING COUNT(*) < 3
OPEN CURSOR_TELEFONO
FETCH CURSOR_TELEFONO INTO @IDTELEFONO, @PRECIO
WHILE @@FETCH_STATUS = 0
BEGIN
    UPDATE TELEFONO SET PRECIO = @PRECIO WHERE IDTELEFONO = @IDTELEFONO
    FETCH NEXT FROM CURSOR_TELEFONO INTO @IDTELEFONO, @PRECIO
END
CLOSE CURSOR_TELEFONO
DEALLOCATE CURSOR_TELEFONO
```

### Código 2
```sql
DECLARE @IDTELEFONO INT, @PRECIO REAL
DECLARE CURSOR_TELEFONO CURSOR FOR SELECT T.IDTELEFONO, T.PRECIO * 0.40 FROM TELEFONO T
    LEFT JOIN VENTADETALLE P ON P.IDTELEFONO = T.IDTELEFONO AND UPPER(LEFT(IMEI, 1)) IN ('A', 'E', 'I', 'O', 'U')
    GROUP BY T.IDTELEFONO, T.PRECIO HAVING COUNT(*) <= 2
OPEN CURSOR_TELEFONO
FETCH NEXT FROM CURSOR_TELEFONO INTO @IDTELEFONO, @PRECIO
WHILE @@FETCH_STATUS = 0
BEGIN
    UPDATE TELEFONO SET PRECIO -= @PRECIO WHERE IDTELEFONO = @IDTELEFONO
    FETCH NEXT FROM CURSOR_TELEFONO INTO @IDTELEFONO, @PRECIO
END
CLOSE CURSOR_TELEFONO
DEALLOCATE CURSOR_TELEFONO
```
"""),

    p(31, "¿Cuál de las siguientes líneas de código contiene errores que evitan que funcione?",
      ["Línea 3", "Línea 5", "Línea 6", "Línea 8"], 2,
      "En la línea 6 el `GROUP BY` solo agrupa por A.IDPELICULA, pero el SELECT también trae A.PRECIO: toda columna no agregada debe estar en el GROUP BY.",
      contexto=DIAG_PELICULAS + """
Se desea crear un cursor para reducir el precio de las películas en un 40%, pero solo aquellas cuyo nombre
empiece con una vocal y que no hayan sido utilizadas más de 3 veces en una venta.

```sql
1.  DECLARE @IDPELICULA INT
2.  DECLARE @PRECIO REAL
3.  DECLARE CURSOR_PELICULA CURSOR
4.  FOR SELECT A.IDPELICULA, A.PRECIO * 0.60 FROM PELICULA A JOIN VENTADETALLE D ON D.IDPELICULA = A.IDPELICULA
5.  WHERE A.NOMBRE NOT LIKE '[^AEIOU]%'
6.  GROUP BY A.IDPELICULA
7.  HAVING COUNT(*) <= 2
8.  OPEN CURSOR_PELICULA
9.  FETCH NEXT FROM CURSOR_PELICULA INTO @IDPELICULA, @PRECIO
10. WHILE @@FETCH_STATUS = 0
11.   BEGIN
12.     UPDATE PELICULA SET PRECIO = @PRECIO WHERE IDPELICULA = @IDPELICULA
13.     FETCH CURSOR_PELICULA INTO @IDPELICULA, @PRECIO
14.   END
15. CLOSE CURSOR_PELICULA
16. DEALLOCATE CURSOR_PELICULA
```
"""),

    p(32, "Según la diapositiva «Crear objetos temporales», ¿cuáles son los dos tipos de objetos temporales que existen en SQL Server?",
      ["Tablas temporales locales y tablas temporales globales", "Vistas temporales y funciones temporales",
       "Procedimientos temporales y activadores temporales", "Variables de tabla y cursores temporales"], 0,
      "Las locales llevan `#` y las globales `##`."),

    p(33, "Se deben quitar los ______ para poder crear un índice único en la columna o columnas.",
      ["valores por defecto", "valores de identidad", "valores nulos", "valores duplicados"], 3,
      "Un índice único no admite dos filas con el mismo valor de clave."),

    p(34, "Según la retroalimentación de la Unidad 4, los roles en SQL Server son las entidades de seguridad que ______ a otras entidades de seguridad.",
      ["agrupan", "respaldan", "encriptan", "eliminan"], 0,
      "Funcionan como los grupos de Windows: agrupan permisos."),

    p(35, "¿Cuál es la sentencia para eliminar una base de datos?",
      ["ERASE DATABASE NOMBRE_BASE", "DELETE DATABASE NOMBRE_BASE", "DROP DATABASE NOMBRE_BASE", "REMOVE DATABASE NOMBRE_BASE"], 2,
      "`DROP` elimina objetos; `DELETE` borra registros."),

    p(36, "Las variables de tabla se pueden usar en lugar de las tablas temporales globales y locales porque son ______ de manejar y disponer de los recursos, lo que hace que el uso sea más eficiente.",
      ["menos seguras", "más fáciles", "más costosas", "más difíciles"], 1,
      "A cambio, no admiten índices."),

    p(37, "La extensión recomendada para el archivo físico es mdf (master data file). ¿A qué tipo de archivo corresponde?",
      ["Archivos de Datos Primarios", "Archivos de datos temporales", "Archivos Log", "Archivos de Datos Secundarios"], 0,
      "Los secundarios usan .ndf y el log .ldf."),

    p(38, "Las transacciones son instrucciones que nos ayudan a controlar la correcta ejecución de ______ en una misma ejecución.",
      ["múltiples índices", "múltiples cursores", "múltiples disparadores", "múltiples sentencias"], 3,
      "Se ejecutan todas o no se ejecuta ninguna."),

    p(39, "¿Cuál de los siguientes enunciados es falso con respecto a los triggers en SQL Server?",
      ["Un trigger (disparador) en una base de datos es un procedimiento que se ejecuta cuando se cumple una determinada condición al realizar una operación",
       "No existe una tabla Updated ya que la actualización reside en Deleted e Inserted",
       "Los disparadores, a diferencia de las restricciones «check», no pueden hacer referencia a campos de otras tablas",
       "Existen 2 tipos de triggers: Triggers DML y Triggers DDL"], 2,
      "Es al revés: los disparadores sí pueden mirar campos de otras tablas, y las restricciones CHECK no."),

    p(40, "La palabra reservada ______ permite realizar búsquedas con subcadenas y posee 4 caracteres comodín (wildcard).",
      ["LIKE", "IN", "EXISTS", "BETWEEN"], 0,
      "Los comodines son `%`, `_`, `[ ]` y `[^ ]`."),

    p(41, "Es la indicación de que se produjo un error en el programa.",
      ["Consultas", "Excepciones", "Transacciones", "Funciones"], 1,
      "La ejecución no termina bien, sino de manera excepcional."),

    p(42, "Evalúa un conjunto de condiciones y retorna como resultado una expresión.",
      ["CASE", "IN", "ANY", "EXISTS"], 0,
      "Tiene dos formas: la sencilla y la de búsqueda."),

    p(43, "En general, ¿cuáles son más eficientes según el material: las tablas temporales locales o las variables de tabla?",
      ["Las tablas temporales globales", "Las variables de tabla", "Las tablas temporales locales",
       "Ambas son igual de eficientes siempre"], 2,
      "Las tablas temporales locales admiten índices, y por eso el material las da como más eficientes."),

    p(44, "¿Cuál es la sentencia para cerrar un cursor?",
      ["DEALLOCATE", "CLOSE", "OPEN", "CLOSE ALL"], 1,
      "Primero `CLOSE` para cerrarlo y después `DEALLOCATE` para liberarlo."),

    p(45, "______ devuelve el estado del error.",
      ["ERROR_PROCEDURE()", "ERROR_MESSAGE()", "ERROR_STATE()", "ERROR_NUMBER()"], 2,
      "`ERROR_STATE()` da el estado; `ERROR_SEVERITY()` la gravedad."),

    p(46, "Un cursor es ______ que nos permite ______ un conjunto de ______ obtenidos a través de una sentencia SELECT fila por fila.",
      ["un método, recorrer, datos", "una variable, recorrer, resultados", "un mecanismo, consultar, datos",
       "una variable, consultar, variables"], 1,
      "Es una variable que recorre el conjunto de resultados fila por fila."),

    p(47, "Es una unidad de trabajo compuesta por diversas tareas, cuyo resultado final debe ser que se ejecuten todas o ninguna de ellas.",
      ["Funciones", "Consultas", "Excepciones", "Transacciones"], 3,
      "Es la atomicidad del test ACID."),

    p(48, "______ devuelve el nombre del procedimiento almacenado que ha provocado el error.",
      ["ERROR_STATE()", "ERROR_SEVERITY()", "ERROR_PROCEDURE()", "ERROR_LINE()"], 2,
      "Útil cuando el error ocurre dentro de un procedimiento."),

    p(49, "Los permisos de los roles de base de datos definidos por el usuario se pueden personalizar con las instrucciones ______.",
      ["COMMIT, ROLLBACK y SAVE", "GRANT, DENY y REVOKE", "CREATE, ALTER y DROP", "BEGIN, TRY y CATCH"], 1,
      "`GRANT` concede, `DENY` deniega y `REVOKE` quita lo concedido o denegado."),

    p(50, "¿Qué tipo de sentencia CASE evalúa solo una expresión con un conjunto de expresiones sencillas para determinar el resultado?",
      ["CASE múltiple", "CASE buscado", "CASE anidado", "CASE simple"], 3,
      "La CASE de búsqueda es la que evalúa condiciones booleanas."),

    p(51, "Las columnas que se utilizan en un índice único se deben establecer en ______.",
      ["NOT NULL", "NULL", "DEFAULT", "IDENTITY"], 0,
      "No pueden admitir valores nulos."),

    p(52, "Una tabla usualmente tiene una columna (o una combinación de columnas) que identifica unívocamente cada fila de la tabla. ¿A qué restricción corresponde?",
      ["Restricciones Check", "Restricciones Unique", "Restricciones Primary Key", "Restricciones Foreign Key"], 2,
      "Una tabla tiene una sola clave primaria y sus columnas no admiten nulos."),

    p(53, "Según la autoevaluación de la unidad, sirve para asegurar que no sean ingresados valores duplicados en columnas específicas que no participan de la clave primaria.",
      ["Restricción UNIQUE", "Restricción PRIMARY KEY", "Restricción DEFAULT", "Restricción CHECK"], 0,
      "`UNIQUE` evita duplicados fuera de la clave primaria."),

    p(54, "La sintaxis de las tablas temporales globales es similar a la de las tablas temporales locales, pero con doble ______.",
      ["-- (guion)", "@@ (arroba)", "## (numeral)", "$$ (signo de dólar)"], 2,
      "Las locales llevan un solo `#`."),

    p(55, "Los operadores EXISTS y NOT EXISTS se emplean para determinar si hay o no ______ en una lista de valores.",
      ["claves foráneas", "datos", "permisos", "índices"], 1,
      "Son un test de existencia: no devuelven registros, solo comprueban si los hay."),

    p(56, "¿Cuál es la sentencia para liberar un cursor?",
      ["DEALLOCATE", "CATCH", "CLOSE", "FETCH NEXT INTO"], 0,
      "`DEALLOCATE` libera los recursos después de cerrarlo con `CLOSE`."),

    p(57, "Solo está disponible en las operaciones INSERT y UPDATE, y en ella están los valores resultantes después de la inserción o actualización.",
      ["inserted", "updated", "selected", "deleted"], 0,
      "En un DELETE la tabla `inserted` queda vacía."),

    p(58, "Definida por el usuario, es una rutina de Transact-SQL o Common Language Runtime (CLR) que acepta parámetros, realiza una acción, como un cálculo complejo, y devuelve el resultado de esa acción como un valor.",
      ["Cursores", "Triggers", "Funciones", "Procedimientos Almacenados"], 2,
      "El valor que devuelve puede ser escalar o una tabla."),

    p(59, "El prefijo ______ se utiliza para indicar que es una tabla temporal local.",
      ["#", "$", "@", "%"], 0,
      "Con `##` sería global y con `@` una variable de tabla."),

    p(60, "Si se intenta crear una vista, una función o un activador (trigger) basado en una tabla temporal local, se recibirá ______.",
      ["un nuevo índice automático", "un mensaje de error", "una copia automática de la tabla",
       "una advertencia sin efecto"], 1,
      "No se pueden crear esos objetos sobre una tabla temporal local."),

    p(61, "¿Cuál de los siguientes NO corresponde a un tipo de procedimiento almacenado según su clasificación por operación de manipulación de datos?",
      ["Procedimientos para la inserción de datos", "Procedimientos para la eliminación de datos",
       "Procedimientos para la encriptación de datos", "Procedimientos para la actualización de datos"], 2,
      "La clasificación sigue las operaciones DML: insertar, consultar, actualizar y eliminar."),

    p(62, "¿Cuántos índices no clúster se puede tener en una tabla?",
      ["1099", "1000", "999", "9999"], 2,
      "Hasta 999, sin importar cómo se creen. Clúster, en cambio, solo uno."),

    p(63, "SQL Server proporciona varios roles para administrar con facilidad los permisos en las bases de datos; según el material, estos roles son como ______ del sistema operativo Microsoft Windows.",
      ["los usuarios", "las unidades organizativas", "los servicios", "los grupos"], 3,
      "Un rol agrupa permisos igual que un grupo de Windows."),

    p(64, "¿Qué es @@TRANCOUNT?",
      ["Es un contador de transacciones", "Es un contador de consultas", "Es un contador de excepciones",
       "Es un contador de filas del cursor"], 0,
      "Un `BEGIN TRANSACTION` lo incrementa en 1."),

    p(65, "Es un conjunto de instrucciones de T-SQL que SQL Server compila en un único plan de ejecución, y se encuentra almacenado en la base de datos para ser ejecutado en cualquier momento.",
      ["Procedimiento almacenado", "Vista", "Función definida por el usuario", "Trigger o disparador"], 0,
      "El plan se compila la primera vez y luego se reutiliza."),

    p(66, "La palabra reservada ______ permite realizar búsquedas en un rango de valores.",
      ["LIKE", "BETWEEN", "IN", "EXISTS"], 1,
      "`BETWEEN valor1 AND valor2` incluye los extremos."),

    p(67, "Relaciona dos tablas e incluye en una tercera solo los registros que satisfacen la condición del join.",
      ["CROSS JOINS", "INNER JOINS", "FULL JOINS", "OUTER JOINS"], 1,
      "Los OUTER conservan también los que no tienen correspondencia."),

    p(68, "Indica que la condición se cumplirá si la comparación es cierta para al menos un elemento del conjunto.",
      ["IN", "ALL", "ANY", "EXISTS"], 2,
      "`ALL` exige que se cumpla para todos los elementos."),

    p(69, "¿Cuál es el objetivo de aprendizaje del Tema 4: Auditoría de bases de datos?",
      ["Crear funciones para obtener datos en forma de tabla o en valores correctamente",
       "Determinar la sintaxis de los procedimientos almacenados para emplear lenguaje de manipulación de datos sin errores",
       "Identificar la sintaxis de las sentencias que utilizan los TRIGGER para su correcta ejecución",
       "Reconocer las técnicas y herramientas de auditoría de bases de datos para asegurar la integridad, seguridad y eficiencia de los datos y sus procesos asociados"], 3,
      "Las otras tres son los objetivos de los temas de funciones, procedimientos y triggers."),

    p(70, "Deseo obtener todas las marcas y la cantidad de modelos que tiene asociado. ¿Cuál de los siguientes enunciados es correcto respecto a los siguientes códigos propuestos?",
      ["Solo la consulta 1 funciona", "Las 2 consultas funcionan", "Solo la consulta 2 funciona",
       "Ninguna consulta funciona"], 0,
      "Está mal la consulta del LEFT JOIN: debe ser al revés, partiendo de MARCA y dejando MODELO como tabla de la derecha.",
      contexto=DIAG_TELEFONOS + """
### Consulta 1
```sql
SELECT NOMBRE, (SELECT COUNT(*) FROM MODELO M WHERE M.IDMARCA = MA.IDMARCA) FROM MARCA MA
```

### Consulta 2
```sql
SELECT MA.NOMBRE, COUNT(MA.IDMARCA) FROM MODELO MO
LEFT JOIN MARCA MA ON MO.IDMARCA = MA.IDMARCA
GROUP BY MA.NOMBRE
```
"""),

    p(71, "Es una columna o combinación de columnas usadas para establecer y asegurar una conexión entre dos tablas.",
      ["Restricciones Foreign Key", "Restricciones Check", "Restricciones Primary Key", "Restricciones Unique"], 0,
      "La clave ajena apunta a la clave primaria de la otra tabla."),

    p(72, "Sobre las tablas temporales globales, el material indica que se puede acceder a ellas desde otras sesiones, que esta opción no es segura y consume muchos recursos, por lo que ______.",
      ["solo puede usarse dentro de una función", "no se recomienda usar esta opción",
       "se recomienda usarla siempre que sea posible", "reemplaza obligatoriamente a las tablas locales"], 1,
      "Conviene conocerlas para corregirlas si alguien las usa."),

    p(73, "¿Cuál de las siguientes líneas de código contiene errores que evitan que funcione?",
      ["Línea 12", "Línea 15", "Línea 14", "Línea 20"], 0,
      "No se tenía que declarar @IDCLIENTE con un valor: como la línea 10 lo pone en 0, la comparación `IS NULL` de la línea 12 nunca se cumple.",
      contexto=DIAG_TELEFONOS + """
Se desea crear un procedimiento almacenado para crear un cliente o editar un cliente aplicando el uso de
transacciones y manejo de excepciones. Se debe tomar en cuenta lo siguiente:

1. Se debe enviar todos los parámetros a excepción del id del cliente.
2. Si el número de cédula ya existe entonces debe editar al cliente, caso contrario crearlo.
3. Si la fecha de nacimiento es nula entonces debe tomar la fecha actual.

```sql
1.  CREATE PROC SP_CLIENTE
2.  @NOMBRES VARCHAR(100),
3.  @CEDULA VARCHAR(10),
4.  @TELEFONO VARCHAR(10),
5.  @FECHA_NAC DATE,
6.  @GENERO INT
7.  AS
8.    BEGIN TRY
9.      BEGIN TRANSACTION
10.       DECLARE @IDCLIENTE INT = 0
11.       SELECT @IDCLIENTE = IDCLIENTE FROM CLIENTE WHERE CEDULA = @CEDULA
12.       IF @IDCLIENTE IS NULL
13.       BEGIN
14.           SELECT @FECHA_NAC = IIF(@FECHA_NAC IS NULL, GETDATE(), @FECHA_NAC)
15.           SELECT @IDCLIENTE = ISNULL(MAX(IDCLIENTE),0) + 1 FROM CLIENTE
16.           INSERT INTO CLIENTE VALUES(@IDCLIENTE,@NOMBRES,@CEDULA,@TELEFONO,@FECHA_NAC,@GENERO)
17.       END
18.       ELSE
19.       BEGIN
20.           UPDATE CLIENTE SET NOMBRES = @NOMBRES, TELEFONO = @TELEFONO, FECHA_NAC = @FECHA_NAC, GENERO = GENERO WHERE CEDULA = @CEDULA
21.       END
22.     COMMIT TRANSACTION
23.   END TRY
24. BEGIN CATCH
25.   ROLLBACK TRANSACTION
26.   SELECT ERROR_MESSAGE()
27. END CATCH
```
"""),

    p(74, "Se desea presentar el nombre del cliente y la edad. ¿Cuál consulta será la correcta?",
      ["SELECT NOMBRES, DATEDIFF(YEAR, FECHA_NAC, GETDATE()) FROM CLIENTE",
       "SELECT NOMBRES, 2024 - YEAR(C.FECHA_NACIMIENTO) FROM CLIENTE C",
       "SELECT NOMBRES, DATEDIFF(FECHA_NAC, YEAR, GETDATE()) FROM CLIENTE",
       "SELECT NOMBRES, YEAR(GETDATE()) - YEAR(C.FECHA_NAC) FROM CLIENTE"], 0,
      "`DATEDIFF` lleva primero la unidad y después las dos fechas; las otras usan columnas o alias que no existen.",
      contexto=DIAG_TELEFONOS),

    p(75, "El objetivo de aprendizaje de los Temas 3 y 4 (Seguridad en bases de datos / Proyecto de base de datos) es identificar los códigos para aplicar seguridad, reconocer beneficios y perjuicios de no aplicar ningún control, y emplear código Transact-SQL para ______ permisos de objetos para los usuarios creados.",
      ["respaldar, restaurar y migrar", "crear, editar y eliminar", "cifrar, firmar y validar",
       "conceder, denegar y revocar"], 3,
      "Son `GRANT`, `DENY` y `REVOKE`."),

    p(76, "Quita un permiso concedido o denegado previamente a una entidad de seguridad.",
      ["REVOKE", "GRANT", "DENY", "CREATE"], 0,
      "Lo deja sin concederse ni denegarse."),

    p(77, "Para obtener el ID principal de un registro recién grabado, es necesario que el campo id sea índice (MySQL) o clave principal (SQL Server) y que además sea ______ (autonumérico).",
      ["auto-decrement", "nullable", "unique manual", "auto-increment"], 3,
      "En SQL Server se declara con `IDENTITY(1,1)`."),

    p(78, "En el procedimiento sp_prueba, el error que se induce intencionalmente es ______.",
      ["una tabla inexistente", "un tipo de dato incorrecto", "un número dividido para cero",
       "una violación de llave primaria"], 2,
      "Al ejecutar `EXEC sp_prueba 10, 0` el control pasa al bloque CATCH."),

    p(79, "Las excepciones se producen cuando la ejecución de un método no termina correctamente, sino que termina de manera ______ como consecuencia de una situación no esperada.",
      ["indexada", "transaccional", "excepcional", "normal"], 2,
      "De ahí viene el nombre de excepción."),

    p(80, "Deseo presentar el total de ventas agrupados por modelo de teléfono. ¿Cuál de las siguientes consultas es la correcta?",
      ["SELECT NOMBRE AS MODELO, SUM(TOTAL) AS TOTAL FROM MODELO M INNER JOIN MARCA MA INNER JOIN ON MA.IDMARCA=M.IDMARCA INNER JOIN TELEFONO T ON T.IDMODELO=M.IDMODELO INNER JOIN VENTADETALLE VD ON VD.IDTELEFONO=T.IDTELEFONO INNER JOIN VENTA V ON VD.IDVENTA = V.IDVENTA GROUP BY NOMBRE",
       "SELECT NOMBRE AS MODELO, SUM(TOTAL) AS TOTAL FROM MODELO M, MARCA MA, TELEFONO T, VENTADETALLE VD, VENTA V WHERE M.IDMODELO=MA.IDMODELO AND MA.IDMARCA=T.IDMARCA AND T.IDTELEFONO=VD.IDTELEFONO AND V.IDVENTA=VD.IDVENTA GROUP BY NOMBRES",
       "SELECT NOMBRE AS MODELO, SUM(TOTAL) AS TOTAL FROM MODELO M INNER JOIN MARCA MA INNER JOIN ON MA.IDMARCA=M.IDMARCA INNER JOIN TELEFONO T ON T.IDMODELO=M.IDMODELO INNER JOIN VENTA V ON V.IDVENTA=T.IDVENTA INNER JOIN VENTADETALLE VD ON VD.IDTELEFONO = T.IDTELEFONO GROUP BY NOMBRES",
       "SELECT NOMBRE AS MODELO, SUM(TOTAL) AS TOTAL FROM MODELO M INNER JOIN MARCA MA INNER JOIN ON MA.IDMARCA=M.IDMARCA INNER JOIN TELEFONO T ON T.IDMODELO=M.IDMODELO INNER JOIN VENTADETALLE VD ON VD.IDTELEFONO=T.IDTELEFONO INNER JOIN VENTA V ON VD.IDVENTA = V.IDVENTA GROUP BY M.NOMBRE"], 3,
      "Hay que agrupar por la columna de la tabla que se está presentando, `M.NOMBRE`, y relacionar bien las cinco tablas.",
      contexto=DIAG_TELEFONOS),

    p(81, "Un cursor se utiliza para el procesamiento individual de las filas devueltas por ______ para una consulta.",
      ["el procedimiento almacenado", "el disparador (trigger)", "el índice clúster",
       "el sistema gestor de base de datos"], 3,
      "El SGBD devuelve el conjunto de resultados y el cursor lo recorre fila por fila."),

    p(82, "Las funciones agregadas (llamadas a veces funciones de conjunto) permiten:",
      ["Ordenar los resultados de una consulta", "Filtrar registros duplicados",
       "Resumir una columna de resultados", "Definir restricciones de columna"], 2,
      "Son SUM, AVG, COUNT, MIN y MAX."),

    p(83, "El siguiente ejemplo visto en clase graba un histórico de saldos cada vez que se modifica un saldo de la tabla cuentas. ¿A qué tipo de objeto corresponde este ejemplo?",
      ["Un procedimiento almacenado de consulta", "Una vista indexada", "Una función escalar",
       "Un trigger (disparador)"], 3,
      "Se ejecuta automáticamente después del UPDATE y lee `deleted` e `inserted`."),

    p(84, "Sobre la tabla ARTICULOS (idArt, nomArticulo, pvp, Cantidad), al ejecutar la sentencia INSERT INTO ARTICULOS (NOMARTICULO, PVP) VALUES ('CARPETA', 11), ¿qué valor tomará la columna Cantidad en la tabla temporal INSERTED?",
      ["CARPETA", "11", "NULL", "0"], 2,
      "No se le asignó valor y la columna no tiene DEFAULT, así que queda nula."),

    p(85, "Un trigger que se ejecuta sobre una sentencia INSERT, UPDATE o DELETE de una tabla o vista se conoce como:",
      ["DDL Trigger", "Trigger de sistema", "DML Trigger", "Trigger lógico"], 2,
      "Los DDL responden a eventos como la creación de tablas."),

    p(86, "Las tablas pueden incluir diferentes tipos de propiedades para asegurar la integridad de los datos: tipos de datos, definiciones NOT NULL, definiciones DEFAULT, restricciones e índices. ¿Cuál de las siguientes NO se menciona como una de esas propiedades?",
      ["Procedimientos almacenados", "Tipos de datos", "Restricciones e índices", "Definiciones DEFAULT"], 0,
      "Un procedimiento no es una propiedad de la tabla."),

    p(87, "¿Cuál de los siguientes enunciados es falso con respecto a las funciones en SQL Server?",
      ["La principal ventaja de una función es que esta puede reutilizarse en código",
       "No pueden insertar datos en otra tabla con la instrucción INTO",
       "Solo se puede anidar hasta 32 funciones al momento de ejecutar",
       "Puede invocar procedimientos dentro de una función"], 3,
      "Es al revés: un procedimiento puede invocar funciones, pero una función no puede ejecutar procedimientos."),

    p(88, "La palabra reservada ______ permite realizar una búsqueda que coincida con una lista de valores.",
      ["IN", "LIKE", "BETWEEN", "EXISTS"], 0,
      "`WHERE idCargo IN (1, 3, 5)`."),

    p(89, "Además de las funciones integradas del sistema, SQL permite crear funciones de usuario consultando tablas de la base de datos e incluso combinando con ______.",
      ["disparadores DDL únicamente", "funciones del sistema u otras funciones de usuario",
       "vistas indexadas exclusivamente", "procedimientos almacenados de otras bases de datos"], 1,
      "Una función puede apoyarse en otras funciones, pero no en procedimientos."),

    p(90, "Las sentencias SQL se dividen en dos categorías: ______ y Lenguaje de manipulación de datos (DML).",
      ["Lenguaje de administración de datos", "Lenguaje de control de transacciones",
       "Lenguaje de consulta estructurado", "Lenguaje de definición de datos (DDL)"], 3,
      "DDL para la estructura (CREATE, ALTER, DROP) y DML para los datos."),

    p(91, "Si la instrucción DML (UPDATE, INSERT o DELETE) no ha afectado a ninguna fila de la tabla, ¿qué ocurre con el trigger y las tablas inserted/deleted?",
      ["Se genera un error de ejecución en el servidor",
       "Las tablas inserted y deleted se eliminan automáticamente de la base de datos",
       "El trigger se ejecutará igual, y las tablas inserted y deleted devolverán un conjunto de datos vacío",
       "El trigger no se ejecuta bajo ninguna circunstancia"], 2,
      "El disparador se ejecuta aunque la instrucción no afecte filas."),

    p(92, "Relacionar correctamente cada concepto con su extensión. 1. Archivo secundario. 2. Archivo lógico. 3. Archivo físico. Extensiones: a) ndf, b) mdf, c) ldf.",
      ["1B, 2C, 3B", "1B, 2B, 3C", "1A, 2C, 3B", "1A, 2B, 3C"], 2,
      "Secundario .ndf, lógico (log) .ldf y físico (primario) .mdf."),

    p(93, "¿Cuáles son los dos tipos de valores que puede devolver una función definida por el usuario en SQL Server?",
      ["Valor escalar y tabla", "Trigger y vista", "Valor booleano y numérico", "Cursor y procedimiento"], 0,
      "El tipo se declara en la cláusula `RETURNS`."),

    p(94, "Se refiere a una estructura de control utilizada para el recorrido (y potencial procesamiento) de los registros del resultado de una consulta.",
      ["Cursor", "Trigger", "Procedimiento almacenado", "Transacciones"], 0,
      "Se recorre mientras `@@FETCH_STATUS = 0`."),

    p(95, "Si ______ encuentra errores y debe cancelarse o revertirse, se borran todas las modificaciones de los datos.",
      ["una transacción", "un procedimiento almacenado", "un cursor", "una consulta"], 0,
      "Es el `ROLLBACK`: o se ejecutan todas las tareas o ninguna."),

    p(96, "En el ejemplo USE BD_Ejemplo3; GRANT SELECT ON OBJECT::Labor TO Consultor; GO, ¿qué permiso se concede al usuario Consultor sobre la tabla Labor?",
      ["DELETE", "SELECT", "EXECUTE", "INSERT"], 1,
      "Solo puede consultar la tabla, no modificarla."),

    p(97, "¿Qué tipo de sentencia CASE evalúa un conjunto de expresiones booleanas para determinar el resultado?",
      ["CASE anidado", "CASE simple", "CASE compuesto", "CASE buscado"], 3,
      "La CASE sencilla compara una sola expresión con valores simples."),

    p(98, "Las construcciones TRY...CATCH no detectan las advertencias o mensajes informativos que tengan una gravedad ______ o inferior.",
      ["20", "100", "10", "25"], 2,
      "Tampoco detectan las atenciones ni el cierre de sesión con KILL."),

    p(99, "Las tablas temporales ______ son más ______. Las variables de tabla también se almacenan en ______.",
      ["globales, accesibles, tempdb", "locales, eficientes, tempdb", "globales, eficientes, tempdb",
       "locales, utilizadas, backup"], 1,
      "Todo lo temporal vive en la base de datos tempdb."),

    p(100, "¿Cuál es el objetivo de aprendizaje del Tema 1: Procedimientos almacenados?",
      ["Identificar la sintaxis de las sentencias que utilizan los TRIGGER para su correcta ejecución",
       "Crear funciones para obtener datos en forma de tabla o en valores correctamente a través del empleo de código de funciones",
       "Determinar la sintaxis de los procedimientos almacenados para poder emplear lenguaje de manipulación de datos sin errores, programar la manipulación de datos a través de código escrito en procedimientos almacenados para reutilizar programación sin problemas",
       "Reconocer las técnicas y herramientas de auditoría de bases de datos para asegurar la integridad, seguridad y eficiencia de los datos"], 2,
      "Las otras tres corresponden a los temas de triggers, funciones y auditoría."),

    p(101, "El otro bloque es un ______ en donde se puede presentar mensajes o sentencias para identificar errores y dar por terminadas las instrucciones.",
      ["BEGIN TRANSACTION, COMMIT TRANSACTION", "BEGIN, END", "CATCH", "TRY"], 2,
      "El `TRY` contiene lo que se intenta ejecutar; el `CATCH` recoge el error."),

    p(102, "La variable ______ devuelve el último ID generado en cualquier tabla de la sesión activa, en todos los ámbitos; hay que tener cuidado porque, al ser independiente del ámbito, se podría obtener el valor de un trigger en vez de la sentencia ejecutada.",
      ["SCOPE_IDENTITY()", "@@IDENTITY", "@@TRANCOUNT", "IDENT_CURRENT('nombre_tabla')"], 1,
      "Por eso se prefiere `SCOPE_IDENTITY()`, que se queda en el ámbito actual."),

    p(103, "Se desea crear la base de datos llamada Examen con un archivo de datos de 10 Mb, un tamaño máximo de 20 Mb y un crecimiento de 1 Mb; el archivo de registro log debe asumir los valores por defecto. ¿Cuál de las siguientes consultas será la correcta?",
      ["Use Master GO Create Database Examen On Primary (NAME = 'Prueba2_Data', FILENAME = 'C:\\sqlserver\\data\\Data.mdf', SIZE = 10Mb, MAXSIZE = 20Mb, FILEGROWTH = 1Mb)",
       "Use Master GO Create DATABASE Examen On Primary (NAME = 'Prueba2_Data', FILENAME = 'C:\\sqlserver\\data\\Data.mdf', SIZE = 20Mb, MAXSIZE = 10Mb, FILEGROWTH = 1Mb)",
       "Use Master GO Create Database Examen On Primary (NAME = 'Prueba2_Data', FILENAME = 'C:\\sqlserver\\data\\Data.mdf', SIZE = 10Mb, MAXSIZE = 1Mb, FILEGROWTH = 20Mb)",
       "Use Master GO Create Database Examen On Primary (NAME = 'Prueba2_Data', FILENAME = 'C:\\sqlserver\\data\\Data.mdf', SIZE = 20Mb, MAXSIZE = 1Mb, FILEGROWTH = 20Mb)"], 0,
      "Hay que respetar el orden del enunciado: SIZE 10 Mb, MAXSIZE 20 Mb y FILEGROWTH 1 Mb. Al no declarar LOG ON, el log toma los valores por defecto."),

    p(104, "Los procedimientos almacenados son almacenados como parte de la base de datos, bajo un solo nombre, y procesados como ______.",
      ["una unidad", "múltiples transacciones independientes", "distintos planes de ejecución",
       "varios módulos separados"], 0,
      "Se compilan en un único plan de ejecución."),

    p(105, "SELECT * permite:",
      ["Recuperar solo la primera columna", "Contar el número de filas", "Eliminar todas las columnas",
       "Recuperar todas las columnas"], 3,
      "El asterisco representa todas las columnas de la tabla."),

    p(106, "La función ______('nombre_tabla') devuelve el último ID generado para una tabla en cualquier sesión y cualquier ámbito, y se utiliza cuando se quiere saber el último ID generado para una tabla distinta de la que se usó en la operación de inserción.",
      ["SCOPE_IDENTITY", "IDENT_CURRENT", "CURRENT_TABLE", "@@IDENTITY"], 1,
      "Es la única de las tres que recibe el nombre de la tabla como parámetro."),

    p(107, "Al momento de ejecutar una sentencia de actualización (UPDATE) sobre una tabla, ¿qué ocurre con las tablas temporales?",
      ["No se genera ninguna tabla temporal durante la actualización",
       "No se crea una tabla sola: se activan temporalmente la tabla DELETED con los datos anteriores y la tabla INSERTED con los datos nuevos",
       "Solo se activa la tabla DELETED con los datos nuevos",
       "Solo se activa la tabla UPDATED con los datos nuevos"], 1,
      "El UPDATE es la única operación en la que las dos tablas tienen datos a la vez."),

    p(108, "Los procedimientos almacenados son una de las herramientas más ______ y versátiles de SQL Server.",
      ["potentes", "inseguras", "obsoletas", "lentas"], 0,
      "Permiten operaciones complejas en pocos pasos y se ejecutan en el servidor."),

    p(109, "Devuelve el número de línea en el que se ha producido el error.",
      ["ERROR_STATE", "ERROR_MESSAGE", "ERROR_NUMBER", "ERROR_LINE"], 3,
      "`ERROR_LINE()` da la línea; `ERROR_NUMBER()` el número del error."),

    p(110, "En SQL, el comando INSERT significa:",
      ["Eliminar registros", "Inserción de registros", "Consultas", "Actualizar registros"], 1,
      "Es la sentencia DML que carga datos en la base."),

    p(111, "Seleccionar el enunciado incorrecto. ¿Cuándo se producen errores en las transacciones?",
      ["Cortes fortuitos de energía", "Datos inválidos o reglas de validación",
       "Errores de hardware o transferencia de información", "Actualizaciones del sistema"], 3,
      "Las causas vistas son índices, datos inválidos, cortes de energía, hardware y transferencia."),

    p(112, "Los índices no clúster existentes en las tablas se vuelven a generar al crear un índice ______.",
      ["de texto completo", "único", "clúster", "no clúster"], 2,
      "Por eso el índice clúster se crea antes que los no clúster."),

    p(113, "Dentro del Tema 1 (Cursores) de la Unidad 3, el subtema 2 corresponde a los valores de sistema usados para ______.",
      ["recorrer data de un cursor", "crear índices con lenguaje DDL",
       "definir sentencias COMMIT y ROLLBACK", "capturar errores con try catch"], 0,
      "Ese valor de sistema es `@@FETCH_STATUS`."),

    p(114, "Es una variable que nos permite recorrer un conjunto de resultados obtenidos a través de una sentencia SELECT fila por fila.",
      ["Transacciones", "Trigger", "Procedimiento almacenado", "Cursor"], 3,
      "Se declara, se abre, se lee con FETCH, se cierra y se libera."),

    p(115, "Es la función que devuelve el último ID generado para cualquier tabla de la sesión activa y en el ámbito actual, y es la función que más se utiliza.",
      ["@@ROWCOUNT", "IDENT_CURRENT('nombre_tabla')", "@@IDENTITY", "SCOPE_IDENTITY()"], 3,
      "Al quedarse en el ámbito actual no se confunde con el ID que genere un trigger."),

    p(116, "Deseo modificar un modelo. ¿Cuál de los siguientes procedimientos es el correcto?",
      ["CREATE PROCEDURE MOD_MODELO (@NOM VARCHAR(50), @MAR VARCHAR(50)) AS UPDATE MODELO SET NOMBRE=@NOM, IDMARCA=@MAR WHERE IDMODELO=@ID",
       "CREATE PROCEDURE MOD_MODELO (@NOM VARCHAR(50), @MAR INT, @ID INT) AS DECLARE @IDMAR VARCHAR(50) = (SELECT IDMARCA FROM MARCA WHERE NOMBRE = @MAR) IF @IDMAR NOT IS NULL UPDATE MODELO SET NOMBRE=@NOM, IDMARCA=@MAR WHERE IDMODELO=@ID",
       "CREATE PROCEDURE MOD_MODELO (@NOM VARCHAR(50), @MAR VARCHAR(50), @ID INT) AS DECLARE @IDMAR INT = (SELECT IDMARCA FROM MARCA WHERE NOMBRE LIKE @MAR) IF @IDMAR NOT IS NULL UPDATE MODELO SET NOMBRE=@NOM, IDMARCA=@IDMAR WHERE IDMODELO=@ID",
       "CREATE PROCEDURE MOD_MODELO (@NOM VARCHAR(50), @MAR VARCHAR(50), @ID INT) AS UPDATE MODELO SET NOMBRE=@NOM, IDMARCA=@MAR WHERE IDMODELO=@ID"], 2,
      "Hay que recibir el id del modelo, buscar el id de la marca por su nombre y guardar ese id, no el texto.",
      contexto=DIAG_TELEFONOS),

    p(117, "El objetivo de aprendizaje del Tema 1 (Transacciones y desencadenadores) es aplicar sentencias que se utilizan en las transacciones empleando enunciados de transacciones para la validación de la correcta manipulación de varias tablas en ______.",
      ["una sola ejecución", "un solo usuario conectado", "una sola tabla", "varias sesiones diferentes"], 0,
      "La transacción agrupa varias tablas en una sola ejecución."),

    p(118, "Se desea crear un procedimiento almacenado para consultar las ventas de un rango específico de fechas; se envía como parámetro la fecha de inicio y la fecha de finalización. Si la fecha de finalización es nula debe tomar la fecha actual. ¿Cuál de las siguientes afirmaciones será la correcta respecto a estos 2 códigos?",
      ["Solo el procedimiento 2 funciona", "Solo el procedimiento 1 funciona", "Los 2 procedimientos funcionan",
       "Los 2 procedimientos no funcionan"], 1,
      "En el procedimiento 2 hay un paréntesis de más en `ISNULL(@FECHA_FIN, GETDATE()))`.",
      contexto="""
### Procedimiento 1
```sql
CREATE PROC SP_CONSULTAR_VENTAS
@FECHA_INICIO DATE,
@FECHA_FIN DATE
AS
BEGIN
    SELECT @FECHA_FIN = IIF(@FECHA_FIN IS NULL, GETDATE(), @FECHA_FIN)
    SELECT * FROM VENTA WHERE FECHA_REGISTRO BETWEEN @FECHA_INICIO AND @FECHA_FIN
END
```

### Procedimiento 2
```sql
CREATE PROCEDURE CONSULTAR_VENTAS
@FECHA_INICIO DATE,
@FECHA_FIN DATE
AS
BEGIN
    SET @FECHA_FIN = ISNULL(@FECHA_FIN, GETDATE()))
    SELECT * FROM VENTA WHERE FECHA_REGISTRO BETWEEN @FECHA_INICIO AND @FECHA_FIN
END
```
"""),

    p(119, "Respecto a la restricción PRIMARY KEY, ¿cuál de los siguientes enunciados es el correcto?",
      ["Una tabla puede tener varias restricciones PRIMARY KEY",
       "Una tabla solo puede tener una PRIMARY KEY y sus columnas no aceptan valores nulos",
       "La restricción PRIMARY KEY permite valores duplicados",
       "Las columnas de la PRIMARY KEY pueden aceptar valores nulos"], 1,
      "La clave primaria identifica unívocamente cada fila."),

    p(120, "El subtema 2 del Tema 2 (Transacciones) trata sobre la definición de sentencias de transacciones, enunciados ______.",
      ["OPEN y CLOSE", "TRY y CATCH", "CREATE y DROP", "COMMIT y ROLLBACK"], 3,
      "`COMMIT` confirma y `ROLLBACK` deshace."),

    p(121, "¿Cuál es el tipo de índice predeterminado (por defecto) en SQL Server?",
      ["FULLTEXT", "CLUSTERED", "UNIQUE", "NONCLUSTERED"], 3,
      "Si no se especifica el tipo en CREATE INDEX, se crea uno no clúster."),

    p(122, "Las tablas se definen en tres pasos: dar el nombre de la tabla, definir cada columna (posiblemente incluyendo restricciones de columna) y, por último, ______.",
      ["definir los índices de la base de datos", "definir los usuarios con acceso a la tabla",
       "definir las restricciones de la tabla", "definir el motor de almacenamiento"], 2,
      "Las restricciones de tabla van al final y pueden abarcar varias columnas."),

    p(123, "SQL Server soporta cuatro clases principales de restricciones. ¿Cuál de los siguientes términos no es una restricción?",
      ["PRIMARY KEY", "CHECK", "FOREIGN KEY", "ISNULL"], 3,
      "`ISNULL` es una función; las cuatro restricciones son PRIMARY KEY, FOREIGN KEY, UNIQUE y CHECK."),

    p(124, "Se conoce como los objetos de administración distribuida de SQL, empleados como uno de los métodos para crear procedimientos almacenados.",
      ["SQL-DMO (SQL Distributed Management Objects)", "Common Language Runtime (CLR)", "ADO.NET",
       "El Transact-SQL (T-SQL)"], 0,
      "Los otros métodos son T-SQL, el Administrador Corporativo y el asistente."),

    p(125, "Deniega un permiso a una entidad de seguridad y evita que la entidad de seguridad herede permisos por su pertenencia a grupos o roles.",
      ["REVOKE", "DROP", "DENY", "GRANT"], 2,
      "`DENY` tiene prioridad sobre los permisos heredados."),

    p(126, "La sentencia ______ se usa para extraer solo los registros que cumplan con una condición. Funciona como un filtro.",
      ["ORDER BY", "GROUP BY", "WHERE", "HAVING"], 2,
      "`HAVING` también filtra, pero grupos, no registros."),

    p(127, "La sentencia SELECT se compone básicamente de tres palabras reservadas. ¿Cuál de ellas especifica las tablas?",
      ["SELECT", "WHERE", "FROM", "GROUP BY"], 2,
      "`SELECT` especifica las columnas y `WHERE` los registros."),

    p(128, "______ devuelve la severidad del error.",
      ["ERROR_LINE()", "ERROR_MESSAGE()", "ERROR_NUMBER()", "ERROR_SEVERITY()"], 3,
      "La gravedad del error, dentro del bloque CATCH."),

    p(129, "¿Cuál de los siguientes enunciados es el correcto de acuerdo a la funcionalidad de los siguientes códigos?",
      ["El código 2 funciona", "El código 1 funciona", "Ambos códigos funcionan", "Ningún código funciona"], 1,
      "En el código 2 da error porque el campo PRECIO está tanto en COMIDA como en VENTADETALLE: existe un error de ambigüedad.",
      contexto=DIAG_COMIDAS + """
Se desea crear un cursor para reducir el precio de las plantas en un 40%, pero solo de aquellas que hayan sido
utilizadas más de 2 veces en una venta y que su nombre no termine en una vocal.

### Código 1
```sql
DECLARE @IDCOMIDA INT
DECLARE @PRECIO REAL
DECLARE CURSOR_COMIDA CURSOR FOR SELECT P.IDCOMIDA, P.PRECIO * 0.60 FROM COMIDA P
    LEFT JOIN VENTADETALLE V ON P.IDCOMIDA = P.IDCOMIDA WHERE NOMBRE LIKE '%[^AEIOU]'
    GROUP BY P.IDCOMIDA, P.PRECIO HAVING COUNT(*) >= 3
OPEN CURSOR_COMIDA
FETCH CURSOR_COMIDA INTO @IDCOMIDA, @PRECIO
WHILE @@FETCH_STATUS = 0
BEGIN
    UPDATE COMIDA SET PRECIO = @PRECIO WHERE IDCOMIDA = @IDCOMIDA
    FETCH CURSOR_COMIDA INTO @IDCOMIDA, @PRECIO
END
CLOSE CURSOR_COMIDA
DEALLOCATE CURSOR_COMIDA
```

### Código 2
```sql
DECLARE @IDCOMIDA INT, @PRECIO REAL
DECLARE CURSOR_COMIDA CURSOR FOR SELECT P.IDCOMIDA, PRECIO * 0.40 FROM COMIDA P, VENTADETALLE V
    WHERE P.IDCOMIDA = V.IDCOMIDA AND NOMBRE NOT LIKE '%[AEIOU]'
    GROUP BY P.IDCOMIDA, PRECIO HAVING COUNT(*) > 2
OPEN CURSOR_COMIDA
FETCH NEXT FROM CURSOR_COMIDA INTO @IDCOMIDA, @PRECIO
WHILE @@FETCH_STATUS = 0
BEGIN
    UPDATE COMIDA SET PRECIO -= @PRECIO WHERE IDCOMIDA = @IDCOMIDA
    FETCH NEXT FROM CURSOR_COMIDA INTO @IDCOMIDA, @PRECIO
END
CLOSE CURSOR_COMIDA
DEALLOCATE CURSOR_COMIDA
```
"""),

    p(130, "Este tipo de archivos contiene la información necesaria para el proceso de recuperación de la base de datos.",
      ["Archivos de datos temporales", "Archivos Log", "Archivos de Datos Secundarios",
       "Archivos de Datos Primarios"], 1,
      "Su extensión recomendada es .ldf (log data file)."),

    p(131, "Graba físicamente todo lo actuado dentro de la transacción.",
      ["Commit Transaction", "Begin Transaction", "Rollback Transaction", "RAISERROR"], 0,
      "`ROLLBACK` hace lo contrario: deshace todo."),

    p(132, "Devuelve el último ID generado para cualquier tabla de la sesión activa y en el ámbito actual. Es la función que más se utiliza.",
      ["SCOPE_IDENTITY()", "@@FETCH_STATUS", "IDENT_CURRENT('nombre_tabla')", "@@IDENTITY"], 0,
      "`@@IDENTITY` abarca todos los ámbitos y puede traer el ID de un trigger."),

    p(133, "¿Cuál de los siguientes enunciados es falso con respecto a los triggers en SQL Server?",
      ["Se activan cuando se desencadena cualquier evento inválido",
       "Los disparadores DML se ejecutan cuando un usuario intenta modificar datos mediante un evento de lenguaje de manipulación de datos",
       "Es una clase especial de procedimiento almacenado que se ejecuta automáticamente cuando se produce un evento en el servidor de bases de datos",
       "Los eventos DML son instrucciones INSERT, UPDATE o DELETE de una tabla o vista"], 0,
      "Los triggers responden a eventos concretos que se definen al crearlos, no a «cualquier evento inválido»."),

    p(134, "Un índice ______ es aquel en el que no se permite que dos filas tengan el mismo valor de clave del índice.",
      ["no clúster", "final", "único", "clúster"], 2,
      "Por eso sirve para restringir datos duplicados."),

    p(135, "Al crear una tabla se debe tener en cuenta el nombre de la tabla, el nombre de cada columna, el tipo y tamaño de los datos de cada columna, la información adicional y ______.",
      ["los usuarios que la consultarán", "las restricciones", "el plan de ejecución", "los respaldos programados"], 1,
      "Las restricciones son el mecanismo estándar para asegurar la integridad de los datos."),
]
