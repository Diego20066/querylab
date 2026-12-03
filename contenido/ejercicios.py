"""Simulador de ejercicios: los cuatro tests prácticos del parcial y los dos componentes.

Cada test trae un solo ejercicio de desarrollo de código T-SQL, parecido al que tomó el
docente, y se elige al azar entre varias variantes (zapatería, florería y farmacia):

    Test 1  eliminaciones con filtros (WHERE, IN, LIKE, BETWEEN)
    Test 2  trigger de eliminación en cascada
    Test 3  cursor que actualiza productos según sus ventas del año actual
    Test 4  procedimiento almacenado con transacciones y manejo de excepciones
    Componente 1  procedimiento que graba o edita (ISNULL) o función que devuelve una tabla
    Componente 2  procedimiento de ventas aleatorias o trigger con cursor y TRY…CATCH

La calificación es automática y no ejecuta el código: lo revisa con una rúbrica de
criterios (la estructura que debe tener la respuesta, las tablas y columnas del
diagrama, el orden de las sentencias...). Cada criterio explica qué faltó y por qué.
"""
from __future__ import annotations

import ast
import operator
import re
from datetime import date

# ---------------------------------------------------------------- esquemas (los diagramas del examen)

_CLIENTE = [("IDCLIENTE", "int"), ("NOMBRES", "varchar(100)"), ("CEDULA", "varchar(10)"),
            ("TELEFONO", "varchar(10)"), ("FECHA_NAC", "date"), ("GENERO", "int")]
_FACTURA = [("IDFACTURA", "int"), ("IDCLIENTE", "int"), ("FECHA_REGISTRO", "date"), ("SUBTOTAL", "real"),
            ("IVA", "real"), ("DSCTO", "real"), ("TOTAL", "real")]


def _detalle(producto: str) -> list[tuple[str, str]]:
    return [("IDFACTURADETALLE", "int"), ("IDFACTURA", "int"), (f"ID{producto}", "int"),
            ("CANT", "int"), ("PRECIO", "real"), ("SUBTOTAL", "real")]


ESQUEMAS = {
    "zapateria": {
        "nombre": "Zapatería",
        "producto": "ZAPATO", "singular": "zapato", "plural": "zapatos",
        "tablas": {
            "FACTURA": _FACTURA,
            "CLIENTE": _CLIENTE,
            "FACTURADETALLE": _detalle("ZAPATO"),
            "ZAPATO": [("IDZAPATO", "int"), ("IDMARCA", "int"), ("IDGENERO", "int"), ("IDTALLA", "int"),
                       ("CODIGO", "varchar(20)"), ("NOMBRE", "varchar(500)"), ("PRECIO", "real"),
                       ("FECHA_INGRESO", "date"), ("STOCK", "int"), ("ACTIVO", "bit")],
            "TALLA": [("IDTALLA", "int"), ("NOMBRE", "varchar(100)")],
            "MARCA": [("IDMARCA", "int"), ("NOMBRE", "varchar(100)")],
            "GENERO": [("IDGENERO", "int"), ("NOMBRE", "varchar(100)")],
        },
        "fks": [("FACTURA", "IDCLIENTE", "CLIENTE"), ("FACTURADETALLE", "IDFACTURA", "FACTURA"),
                ("FACTURADETALLE", "IDZAPATO", "ZAPATO"), ("ZAPATO", "IDMARCA", "MARCA"),
                ("ZAPATO", "IDGENERO", "GENERO"), ("ZAPATO", "IDTALLA", "TALLA")],
    },
    "floreria": {
        "nombre": "Florería",
        "producto": "FLOR", "singular": "flor", "plural": "flores",
        "tablas": {
            "FACTURA": _FACTURA,
            "CLIENTE": _CLIENTE,
            "FACTURADETALLE": _detalle("FLOR"),
            "FLOR": [("IDFLOR", "int"), ("IDTIPOFLOR", "int"), ("IDPROVEEDOR", "int"), ("IDCOLOR", "int"),
                     ("CODIGO", "varchar(20)"), ("NOMBRE", "varchar(500)"), ("PRECIO", "real"),
                     ("FECHA_INGRESO", "date"), ("STOCK", "int"), ("ACTIVO", "bit")],
            "TIPOFLOR": [("IDTIPOFLOR", "int"), ("NOMBRE", "varchar(100)")],
            "PROVEEDOR": [("IDPROVEEDOR", "int"), ("NOMBRE", "varchar(100)"), ("RUC", "varchar(13)"),
                          ("DIRECCION", "varchar(200)"), ("TELEFONO", "varchar(20)"), ("CORREO", "varchar(100)")],
            "COLOR": [("IDCOLOR", "int"), ("NOMBRE", "varchar(50)")],
        },
        "fks": [("FACTURA", "IDCLIENTE", "CLIENTE"), ("FACTURADETALLE", "IDFACTURA", "FACTURA"),
                ("FACTURADETALLE", "IDFLOR", "FLOR"), ("FLOR", "IDTIPOFLOR", "TIPOFLOR"),
                ("FLOR", "IDPROVEEDOR", "PROVEEDOR"), ("FLOR", "IDCOLOR", "COLOR")],
    },
    "farmacia": {
        "nombre": "Farmacia",
        "producto": "MEDICAMENTO", "singular": "medicamento", "plural": "medicamentos",
        "tablas": {
            "FACTURA": _FACTURA,
            "CLIENTE": _CLIENTE,
            "FACTURADETALLE": _detalle("MEDICAMENTO"),
            "MEDICAMENTO": [("IDMEDICAMENTO", "int"), ("IDLABORATORIO", "int"), ("IDPRESENTACION", "int"),
                            ("CODIGO", "varchar(20)"), ("NOMBRE", "varchar(500)"), ("PRECIO", "real"),
                            ("FECHA_VENCIMIENTO", "date"), ("REQUIERE_RECETA", "bit"), ("STOCK", "int"),
                            ("ACTIVO", "bit")],
            "LABORATORIO": [("IDLABORATORIO", "int"), ("RUC", "varchar(13)"), ("NOMBRE", "varchar(100)"),
                            ("DIRECCION", "varchar(200)"), ("TELEFONO", "varchar(20)"), ("CORREO", "varchar(100)")],
            "PRESENTACION": [("IDPRESENTACION", "int"), ("NOMBRE", "varchar(100)")],
        },
        "fks": [("FACTURA", "IDCLIENTE", "CLIENTE"), ("FACTURADETALLE", "IDFACTURA", "FACTURA"),
                ("FACTURADETALLE", "IDMEDICAMENTO", "MEDICAMENTO"), ("MEDICAMENTO", "IDLABORATORIO", "LABORATORIO"),
                ("MEDICAMENTO", "IDPRESENTACION", "PRESENTACION")],
    },
}

# Cómo se nombra cada tabla en el enunciado: (con artículo, género m/f)
NOMBRES = {
    "TIPOFLOR": ("el tipo de flor", "m"), "PROVEEDOR": ("el proveedor", "m"), "COLOR": ("el color", "m"),
    "MARCA": ("la marca", "f"), "TALLA": ("la talla", "f"), "GENERO": ("el género", "m"),
    "LABORATORIO": ("el laboratorio", "m"), "PRESENTACION": ("la presentación", "f"),
    "CLIENTE": ("el cliente", "m"), "FLOR": ("la flor", "f"), "ZAPATO": ("el zapato", "m"),
    "MEDICAMENTO": ("el medicamento", "m"), "FACTURA": ("la factura", "f"),
}


def diagrama(clave: str) -> list[dict]:
    """Tablas del esquema listas para dibujar: columnas, tipo, PK y a qué tabla apunta cada FK."""
    e = ESQUEMAS[clave]
    fk = {(t, c): p for t, c, p in e["fks"]}
    return [{"nombre": t, "columnas": [{"nombre": c, "tipo": tipo, "pk": i == 0, "fk": fk.get((t, c))}
                                        for i, (c, tipo) in enumerate(cols)]}
            for t, cols in e["tablas"].items()]


# ---------------------------------------------------------------- variantes de cada test

def _t1(clave, esquema, enunciado, ops, solucion, tablas=None):
    return {"clave": clave, "esquema": esquema, "enunciado": enunciado, "ops": ops,
            "tablas": tablas, "solucion": solucion.strip()}


TEST1 = [
    _t1("zapateria-libre", "zapateria",
        "Realiza 3 eliminaciones de registros de cualquiera de las tablas de la base de datos. Debes usar filtros "
        "con WHERE y, entre las tres, usar al menos una vez IN, LIKE y BETWEEN.",
        ["IN", "LIKE", "BETWEEN"], """
-- 1. IN: los detalles de los zapatos de las marcas 3 y 5
DELETE FROM FACTURADETALLE
WHERE IDZAPATO IN (SELECT IDZAPATO FROM ZAPATO WHERE IDMARCA IN (3, 5));

-- 2. BETWEEN: los detalles de las facturas 10 a 20
DELETE FROM FACTURADETALLE
WHERE IDFACTURA BETWEEN 10 AND 20;

-- 3. LIKE: las tallas cuyo nombre empieza con 'X' y que ningún zapato usa
DELETE FROM TALLA
WHERE NOMBRE LIKE 'X%'
  AND IDTALLA NOT IN (SELECT IDTALLA FROM ZAPATO);
"""),
    _t1("zapateria-ventas", "zapateria",
        "Realiza estas 3 eliminaciones en la base de la zapatería:\n"
        "1. Los detalles de las facturas registradas entre el 01/01/2023 y el 31/03/2023 (usa IN con una subconsulta y BETWEEN).\n"
        "2. Las facturas registradas en ese mismo rango de fechas.\n"
        "3. Los clientes cuyo nombre empiece con «Jo» y que no tengan facturas (usa LIKE).",
        ["IN", "BETWEEN", "LIKE"], """
-- 1. Detalles de las facturas del primer trimestre de 2023
DELETE FROM FACTURADETALLE
WHERE IDFACTURA IN (SELECT IDFACTURA FROM FACTURA
                    WHERE FECHA_REGISTRO BETWEEN '2023-01-01' AND '2023-03-31');

-- 2. Las facturas de ese rango (ya no tienen detalles)
DELETE FROM FACTURA
WHERE FECHA_REGISTRO BETWEEN '2023-01-01' AND '2023-03-31';

-- 3. Clientes que empiezan con 'Jo' y no tienen facturas
DELETE FROM CLIENTE
WHERE NOMBRES LIKE 'Jo%'
  AND IDCLIENTE NOT IN (SELECT IDCLIENTE FROM FACTURA);
""", tablas=["FACTURADETALLE", "FACTURA", "CLIENTE"]),
    _t1("floreria-libre", "floreria",
        "Realiza 3 eliminaciones de registros de cualquiera de las tablas de la base de la florería. Debes usar "
        "filtros con WHERE y, entre las tres, usar al menos una vez IN, LIKE y BETWEEN.",
        ["IN", "LIKE", "BETWEEN"], """
-- 1. LIKE: proveedores con correo de prueba que no tienen flores
DELETE FROM PROVEEDOR
WHERE CORREO LIKE '%@prueba.com'
  AND IDPROVEEDOR NOT IN (SELECT IDPROVEEDOR FROM FLOR);

-- 2. IN: los detalles de las flores de los colores 2 y 4
DELETE FROM FACTURADETALLE
WHERE IDFLOR IN (SELECT IDFLOR FROM FLOR WHERE IDCOLOR IN (2, 4));

-- 3. BETWEEN: detalles con cantidad entre 0 y 1
DELETE FROM FACTURADETALLE
WHERE CANT BETWEEN 0 AND 1;
"""),
    _t1("floreria-catalogo", "floreria",
        "Realiza estas 3 eliminaciones en la base de la florería:\n"
        "1. Los detalles de factura de las flores inactivas, ACTIVO = 0 (usa IN con una subconsulta).\n"
        "2. Las flores inactivas cuyo precio esté entre 0 y 2 dólares (usa BETWEEN).\n"
        "3. Los colores cuyo nombre termine en «o» y que ninguna flor use (usa LIKE).",
        ["IN", "BETWEEN", "LIKE"], """
-- 1. Detalles de las flores inactivas
DELETE FROM FACTURADETALLE
WHERE IDFLOR IN (SELECT IDFLOR FROM FLOR WHERE ACTIVO = 0);

-- 2. Flores inactivas con precio entre 0 y 2
DELETE FROM FLOR
WHERE ACTIVO = 0
  AND PRECIO BETWEEN 0 AND 2;

-- 3. Colores que terminan en 'o' y que ninguna flor usa
DELETE FROM COLOR
WHERE NOMBRE LIKE '%o'
  AND IDCOLOR NOT IN (SELECT IDCOLOR FROM FLOR);
""", tablas=["FACTURADETALLE", "FLOR", "COLOR"]),
    _t1("farmacia-libre", "farmacia",
        "Realiza 3 eliminaciones de registros de cualquiera de las tablas de la base de la farmacia. Debes usar "
        "filtros con WHERE y, entre las tres, usar al menos una vez IN, LIKE y BETWEEN.",
        ["IN", "LIKE", "BETWEEN"], """
-- 1. IN: los detalles de los medicamentos de los laboratorios 1 y 7
DELETE FROM FACTURADETALLE
WHERE IDMEDICAMENTO IN (SELECT IDMEDICAMENTO FROM MEDICAMENTO WHERE IDLABORATORIO IN (1, 7));

-- 2. BETWEEN: los detalles con subtotal entre 0 y 0.50
DELETE FROM FACTURADETALLE
WHERE SUBTOTAL BETWEEN 0 AND 0.50;

-- 3. LIKE: presentaciones que contienen 'muestra' y que ningún medicamento usa
DELETE FROM PRESENTACION
WHERE NOMBRE LIKE '%muestra%'
  AND IDPRESENTACION NOT IN (SELECT IDPRESENTACION FROM MEDICAMENTO);
"""),
    _t1("farmacia-vencidos", "farmacia",
        "Realiza estas 3 eliminaciones en la base de la farmacia:\n"
        "1. Los detalles de factura de los medicamentos vencidos entre el 01/01/2020 y el 31/12/2023 (usa IN con una subconsulta).\n"
        "2. Los medicamentos vencidos en ese mismo rango de fechas (usa BETWEEN).\n"
        "3. Las presentaciones cuyo nombre contenga «sobre» y que ningún medicamento use (usa LIKE).",
        ["IN", "BETWEEN", "LIKE"], """
-- 1. Detalles de los medicamentos vencidos entre 2020 y 2023
DELETE FROM FACTURADETALLE
WHERE IDMEDICAMENTO IN (SELECT IDMEDICAMENTO FROM MEDICAMENTO
                        WHERE FECHA_VENCIMIENTO BETWEEN '2020-01-01' AND '2023-12-31');

-- 2. Los medicamentos vencidos en ese rango
DELETE FROM MEDICAMENTO
WHERE FECHA_VENCIMIENTO BETWEEN '2020-01-01' AND '2023-12-31';

-- 3. Presentaciones que contienen 'sobre' y no se usan
DELETE FROM PRESENTACION
WHERE NOMBRE LIKE '%sobre%'
  AND IDPRESENTACION NOT IN (SELECT IDPRESENTACION FROM MEDICAMENTO);
""", tablas=["FACTURADETALLE", "MEDICAMENTO", "PRESENTACION"]),
]


def _t2(esquema, padre, hijo):
    nombre, _ = NOMBRES[padre]
    sin_articulo = nombre.split(" ", 1)[1]
    return {"clave": f"{esquema}-{padre.lower()}", "esquema": esquema, "padre": padre, "hijo": hijo,
            "nieto": "FACTURADETALLE",
            "enunciado": f"Crea un TRIGGER que se ejecute al eliminar un registro de la tabla {padre} y que permita "
                         f"realizar la eliminación en cascada de todos los registros relacionados en las tablas "
                         f"dependientes. El trigger deberá garantizar que, al eliminar {nombre}, también se eliminen "
                         f"correctamente todos los registros asociados a dicho {sin_articulo}."
                         if NOMBRES[padre][1] == "m" else
                         f"Crea un TRIGGER que se ejecute al eliminar un registro de la tabla {padre} y que permita "
                         f"realizar la eliminación en cascada de todos los registros relacionados en las tablas "
                         f"dependientes. El trigger deberá garantizar que, al eliminar {nombre}, también se eliminen "
                         f"correctamente todos los registros asociados a dicha {sin_articulo}."}


TEST2 = [
    _t2("floreria", "TIPOFLOR", "FLOR"),
    _t2("floreria", "PROVEEDOR", "FLOR"),
    _t2("floreria", "COLOR", "FLOR"),
    _t2("zapateria", "MARCA", "ZAPATO"),
    _t2("zapateria", "TALLA", "ZAPATO"),
    _t2("zapateria", "GENERO", "ZAPATO"),
    _t2("farmacia", "LABORATORIO", "MEDICAMENTO"),
    _t2("farmacia", "PRESENTACION", "MEDICAMENTO"),
    _t2("zapateria", "CLIENTE", "FACTURA"),
]


def _t3(esquema, metrica, op, umbral, accion, valor):
    return {"clave": f"{esquema}-{accion}-{metrica}-{umbral}", "esquema": esquema, "metrica": metrica,
            "op": op, "umbral": umbral, "accion": accion, "valor": valor}


TEST3 = [
    _t3("farmacia", "dinero", ">", 250, "precio", 30),
    _t3("zapateria", "dinero", ">", 500, "precio", 15),
    _t3("floreria", "dinero", "<", 100, "precio", -10),
    _t3("farmacia", "unidades", "<", 10, "precio", -20),
    _t3("zapateria", "unidades", ">", 5, "stock", 10),
    _t3("floreria", "unidades", "<", 5, "activo", 0),
    _t3("floreria", "dinero", ">", 300, "precio", 25),
]


def _t4(esquema, reglas):
    return {"clave": esquema + "-" + "-".join(f"{t.lower()}{r[0]}" for t, r in reglas), "esquema": esquema,
            "reglas": reglas}


TEST4 = [
    _t4("farmacia", [("LABORATORIO", "ultimo"), ("PRESENTACION", "insertar")]),
    _t4("farmacia", [("LABORATORIO", "insertar"), ("PRESENTACION", "ultimo")]),
    _t4("zapateria", [("MARCA", "ultimo"), ("TALLA", "insertar"), ("GENERO", "ultimo")]),
    _t4("zapateria", [("MARCA", "insertar"), ("TALLA", "ultimo"), ("GENERO", "insertar")]),
    _t4("floreria", [("TIPOFLOR", "insertar"), ("PROVEEDOR", "ultimo"), ("COLOR", "insertar")]),
    _t4("floreria", [("TIPOFLOR", "ultimo"), ("PROVEEDOR", "insertar"), ("COLOR", "ultimo")]),
]

# ---------------------------------------------------------------- Componente 1: procedimiento que graba o edita / función que devuelve una tabla

_EJEMPLOS = {"NOMBRES": "'Ana Pérez'", "NOMBRE": "'Nuevo registro'", "CEDULA": "'0912345678'",
             "TELEFONO": "'0991234567'", "RUC": "'0991234567001'", "DIRECCION": "'Av. 9 de Octubre'",
             "CORREO": "'ventas@correo.com'", "CODIGO": "'Z-001'"}


def _ejemplo(col: str, tipo: str) -> str:
    if col in _EJEMPLOS:
        return _EJEMPLOS[col]
    if tipo == "date":
        return "'1990-05-14'"
    if tipo == "real":
        return "25.50"
    if tipo.startswith("varchar"):
        return "'texto'"
    return "1"


def _c1_sp(esquema: str, tabla: str, clave: str, que_clave: str, fem_clave: bool) -> dict:
    cols = ESQUEMAS[esquema]["tablas"][tabla]
    idc = cols[0][0]
    nombre, gen = NOMBRES.get(tabla, (f"el {tabla.lower()}", "m"))
    sin_art = nombre.split(" ", 1)[1]
    un = "una" if gen == "f" else "un"
    del_ = "de la" if gen == "f" else "del"
    ingresad = "ingresada" if fem_clave else "ingresado"
    enun = (f"Crea un procedimiento almacenado para poder crear {un} {tabla}, tomando en cuenta lo siguiente:\n"
            f"1. Envía todos los parámetros {del_} {sin_art} con excepción del id. El id {del_} {sin_art} se debe "
            f"generar dentro del procedimiento, tomando en cuenta que la tabla está vacía: debes usar ISNULL.\n"
            f"2. Si {que_clave} {ingresad} ya existe, no debe registrar {un} {sin_art} nuevo"
            f"{'a' if gen == 'f' else ''}: en ese caso actualiza sus datos; caso contrario debe grabar "
            f"{'la' if gen == 'f' else 'el'} {sin_art}.\n"
            f"3. Presenta un mensaje de GRABADO si graba o EDITADO si actualiza.")
    params = ",\n".join(f"    @{c} {tipo.upper()}" for c, tipo in cols[1:])
    sets = ",\n            ".join(f"{c} = @{c}" for c, _ in cols[1:] if c != clave)
    lista = ", ".join(c for c, _ in cols)
    valores = ", ".join(f"@{c}" for c, _ in cols)
    ejemplo = ", ".join(_ejemplo(c, tipo) for c, tipo in cols[1:])
    sol = f"""CREATE OR ALTER PROCEDURE SP_GRABAR_{tabla}
{params}
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @{idc} INT;

    IF EXISTS (SELECT 1 FROM {tabla} WHERE {clave} = @{clave})
    BEGIN
        -- 2. {que_clave[0].upper() + que_clave[1:]} ya existe: no se registra otro, se actualizan sus datos
        UPDATE {tabla}
        SET {sets}
        WHERE {clave} = @{clave};

        PRINT 'EDITADO';               -- 3.
    END
    ELSE
    BEGIN
        -- 1. El id se genera aquí. Con la tabla vacía MAX devuelve NULL: por eso ISNULL(..., 0) + 1
        SELECT @{idc} = ISNULL(MAX({idc}), 0) + 1 FROM {tabla};

        INSERT INTO {tabla} ({lista})
        VALUES ({valores});

        PRINT 'GRABADO';               -- 3.
    END
END
GO

-- Prueba: la primera vez graba, la segunda edita
EXEC SP_GRABAR_{tabla} {ejemplo};"""
    return {"clave": f"{esquema}-sp-{tabla.lower()}", "esquema": esquema, "tipo": "sp", "tabla": tabla,
            "unica": clave, "enunciado": enun, "solucion": sol}


_EDAD = (r"(DATEDIFF\s*\(\s*(?:YEAR|YY|YYYY)\s*,[^;]{0,60}?FECHA_NAC|"
         r"YEAR\s*\(\s*(?:GETDATE|SYSDATETIME)\s*\(\s*\)\s*\)\s*-\s*YEAR\s*\(\s*(?:\w+\.)?FECHA_NAC|"
         r"DATEPART\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*(?:GETDATE|SYSDATETIME)\s*\(\s*\)\s*\)\s*-\s*DATEPART\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*(?:\w+\.)?FECHA_NAC)")


def _c1_fn(clave, esquema, enun, sol, tablas, uniones, columnas, filtro):
    """columnas: [(etiqueta, regex que debe aparecer en el SELECT, veces)]."""
    return {"clave": clave, "esquema": esquema, "tipo": "fn", "enunciado": enun, "solucion": sol.strip(),
            "tablas": tablas, "uniones": uniones, "columnas": columnas, "filtro": filtro}


TEST5 = [
    _c1_sp("zapateria", "CLIENTE", "CEDULA", "la cédula", True),
    _c1_fn("zapateria-fn-anio-nac", "zapateria",
           "Crea una FUNCIÓN que tome en cuenta lo siguiente:\n"
           "1. La función debe devolver una tabla y se le debe enviar el año de nacimiento.\n"
           "2. Debe presentar el nombre del cliente, su edad, el nombre de los zapatos comprados y el subtotal "
           "de la FACTURADETALLE.\n"
           "3. La condición de la consulta debe ser que el año de la fecha de nacimiento de los clientes coincida "
           "con el parámetro del año de nacimiento enviado.", """
CREATE OR ALTER FUNCTION FN_COMPRAS_POR_ANIO_NAC (@ANIO INT)
RETURNS TABLE                       -- 1. devuelve una tabla
AS
RETURN
(
    -- 2. Nombre del cliente, edad, zapato comprado y subtotal del detalle
    SELECT C.NOMBRES,
           DATEDIFF(YEAR, C.FECHA_NAC, GETDATE()) AS EDAD,
           Z.NOMBRE AS ZAPATO,
           FD.SUBTOTAL
    FROM CLIENTE C
    INNER JOIN FACTURA F         ON F.IDCLIENTE  = C.IDCLIENTE
    INNER JOIN FACTURADETALLE FD ON FD.IDFACTURA = F.IDFACTURA
    INNER JOIN ZAPATO Z          ON Z.IDZAPATO   = FD.IDZAPATO
    WHERE YEAR(C.FECHA_NAC) = @ANIO -- 3. el año de nacimiento coincide con el parámetro
);
GO

SELECT * FROM FN_COMPRAS_POR_ANIO_NAC(1990);""",
           ["CLIENTE", "FACTURA", "FACTURADETALLE", "ZAPATO"], ["IDCLIENTE", "IDFACTURA", "IDZAPATO"],
           [("el nombre del cliente", r"\bNOMBRES\b", 1), ("la edad", _EDAD, 1),
            ("el nombre del zapato", r"\bNOMBRE\b", 1), ("el subtotal del detalle", r"\bSUBTOTAL\b", 1)],
           "FECHA_NAC"),
    _c1_sp("floreria", "PROVEEDOR", "RUC", "el RUC", False),
    _c1_fn("floreria-fn-anio-venta", "floreria",
           "Crea una FUNCIÓN que tome en cuenta lo siguiente:\n"
           "1. La función debe devolver una tabla y se le debe enviar el año de las ventas.\n"
           "2. Debe presentar la cédula y el nombre del cliente, la fecha de la factura, el nombre de las flores "
           "compradas, la cantidad y el subtotal de la FACTURADETALLE.\n"
           "3. La condición de la consulta debe ser que el año de la fecha de registro de las facturas coincida "
           "con el parámetro enviado.", """
CREATE OR ALTER FUNCTION FN_VENTAS_POR_ANIO (@ANIO INT)
RETURNS TABLE
AS
RETURN
(
    SELECT C.CEDULA,
           C.NOMBRES,
           F.FECHA_REGISTRO,
           FL.NOMBRE AS FLOR,
           FD.CANT,
           FD.SUBTOTAL
    FROM FACTURA F
    INNER JOIN CLIENTE C         ON C.IDCLIENTE  = F.IDCLIENTE
    INNER JOIN FACTURADETALLE FD ON FD.IDFACTURA = F.IDFACTURA
    INNER JOIN FLOR FL           ON FL.IDFLOR    = FD.IDFLOR
    WHERE YEAR(F.FECHA_REGISTRO) = @ANIO
);
GO

SELECT * FROM FN_VENTAS_POR_ANIO(2025);""",
           ["CLIENTE", "FACTURA", "FACTURADETALLE", "FLOR"], ["IDCLIENTE", "IDFACTURA", "IDFLOR"],
           [("la cédula", r"\bCEDULA\b", 1), ("el nombre del cliente", r"\bNOMBRES\b", 1),
            ("la fecha de la factura", r"\bFECHA_REGISTRO\b", 1), ("el nombre de la flor", r"\bNOMBRE\b", 1),
            ("la cantidad", r"\bCANT\b", 1), ("el subtotal del detalle", r"\bSUBTOTAL\b", 1)],
           "FECHA_REGISTRO"),
    _c1_sp("farmacia", "LABORATORIO", "RUC", "el RUC", False),
    _c1_fn("farmacia-fn-anio-nac", "farmacia",
           "Crea una FUNCIÓN que tome en cuenta lo siguiente:\n"
           "1. La función debe devolver una tabla y se le debe enviar el año de nacimiento.\n"
           "2. Debe presentar el nombre del cliente, su edad, el nombre de los medicamentos comprados, el nombre "
           "de su laboratorio y el subtotal de la FACTURADETALLE.\n"
           "3. La condición de la consulta debe ser que el año de la fecha de nacimiento de los clientes coincida "
           "con el parámetro del año de nacimiento enviado.", """
CREATE OR ALTER FUNCTION FN_MEDICAMENTOS_POR_ANIO_NAC (@ANIO INT)
RETURNS TABLE
AS
RETURN
(
    SELECT C.NOMBRES,
           DATEDIFF(YEAR, C.FECHA_NAC, GETDATE()) AS EDAD,
           M.NOMBRE AS MEDICAMENTO,
           L.NOMBRE AS LABORATORIO,
           FD.SUBTOTAL
    FROM CLIENTE C
    INNER JOIN FACTURA F         ON F.IDCLIENTE      = C.IDCLIENTE
    INNER JOIN FACTURADETALLE FD ON FD.IDFACTURA     = F.IDFACTURA
    INNER JOIN MEDICAMENTO M     ON M.IDMEDICAMENTO  = FD.IDMEDICAMENTO
    INNER JOIN LABORATORIO L     ON L.IDLABORATORIO  = M.IDLABORATORIO
    WHERE YEAR(C.FECHA_NAC) = @ANIO
);
GO

SELECT * FROM FN_MEDICAMENTOS_POR_ANIO_NAC(1985);""",
           ["CLIENTE", "FACTURA", "FACTURADETALLE", "MEDICAMENTO", "LABORATORIO"],
           ["IDCLIENTE", "IDFACTURA", "IDMEDICAMENTO", "IDLABORATORIO"],
           [("el nombre del cliente", r"\bNOMBRES\b", 1), ("la edad", _EDAD, 1),
            ("el nombre del medicamento y el del laboratorio", r"\bNOMBRE\b", 2),
            ("el subtotal del detalle", r"\bSUBTOTAL\b", 1)],
           "FECHA_NAC"),
    _c1_sp("zapateria", "ZAPATO", "CODIGO", "el código", False),
]


# ---------------------------------------------------------------- Componente 2: ventas aleatorias / trigger con cursor

def _c2_gen(esquema, detalles, cant, iva=15, activos=False, stock=False) -> dict:
    e = ESQUEMAS[esquema]
    prod, plural = e["producto"], e["plural"]
    a, b = detalles
    ca, cb = cant
    lineas = [
        "Crea un procedimiento almacenado que genere un número de ventas aleatorias, tomando en cuenta lo siguiente:",
        "1. Se debe enviar un parámetro con el número de ventas a generar.",
        "2. Se debe tomar la última fecha de ventas que exista (FECHA_REGISTRO de FACTURA) y, a partir de esa "
        "fecha, generar fechas aleatorias para las nuevas facturas.",
        f"3. Por cada factura se deben generar entre {a} y {b} detalles de venta, con una cantidad aleatoria "
        f"entre {ca} y {cb}.",
        f"4. Se deben tomar el cliente y los id de los {plural} con sus precios de forma aleatoria"
        + (" (solo los que estén activos, ACTIVO = 1)." if activos else "."),
    ]
    n = 5
    if stock:
        lineas.append(f"{n}. Por cada detalle se debe descontar del STOCK la cantidad vendida.")
        n += 1
    lineas.append(f"{n}. Al final de cada iteración de venta se debe calcular el total a pagar (SUBTOTAL, IVA del "
                  f"{iva}% y TOTAL) y actualizar el registro de la factura.")
    filtro = "\n            WHERE ACTIVO = 1" if activos else ""
    descuenta = (f"""
            UPDATE {prod} SET STOCK = STOCK - @CANT WHERE ID{prod} = @ID{prod};
""" if stock else "")
    sol = f"""CREATE OR ALTER PROCEDURE SP_GENERAR_VENTAS
    @NUMERO_VENTAS INT                         -- 1. cuántas ventas generar
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @I INT = 1, @J INT, @NDETALLES INT;
    DECLARE @FECHA DATE, @IDFACTURA INT, @IDCLIENTE INT, @IDDETALLE INT;
    DECLARE @ID{prod} INT, @PRECIO REAL, @CANT INT;

    -- 2. La última fecha de ventas (si todavía no hay ventas, hoy)
    SELECT @FECHA = ISNULL(MAX(FECHA_REGISTRO), CAST(GETDATE() AS DATE)) FROM FACTURA;

    WHILE @I <= @NUMERO_VENTAS
    BEGIN
        -- Fecha aleatoria a partir de la última: de 0 a 5 días después
        SET @FECHA = DATEADD(DAY, ABS(CHECKSUM(NEWID())) % 6, @FECHA);

        -- Cliente al azar y la cabecera de la factura (los totales se calculan al final)
        SELECT TOP 1 @IDCLIENTE = IDCLIENTE FROM CLIENTE ORDER BY NEWID();
        SELECT @IDFACTURA = ISNULL(MAX(IDFACTURA), 0) + 1 FROM FACTURA;
        INSERT INTO FACTURA (IDFACTURA, IDCLIENTE, FECHA_REGISTRO, SUBTOTAL, IVA, DSCTO, TOTAL)
        VALUES (@IDFACTURA, @IDCLIENTE, @FECHA, 0, 0, 0, 0);

        -- 3. Entre {a} y {b} detalles
        SET @NDETALLES = {a} + ABS(CHECKSUM(NEWID())) % {b - a + 1};
        SET @J = 1;
        WHILE @J <= @NDETALLES
        BEGIN
            -- 4. {e['singular'].capitalize()} y precio al azar
            SELECT TOP 1 @ID{prod} = ID{prod}, @PRECIO = PRECIO
            FROM {prod}{filtro}
            ORDER BY NEWID();

            SET @CANT = {ca} + ABS(CHECKSUM(NEWID())) % {cb - ca + 1};
            SELECT @IDDETALLE = ISNULL(MAX(IDFACTURADETALLE), 0) + 1 FROM FACTURADETALLE;

            INSERT INTO FACTURADETALLE (IDFACTURADETALLE, IDFACTURA, ID{prod}, CANT, PRECIO, SUBTOTAL)
            VALUES (@IDDETALLE, @IDFACTURA, @ID{prod}, @CANT, @PRECIO, @CANT * @PRECIO);
{descuenta}
            SET @J = @J + 1;
        END

        -- {n}. Total a pagar de la venta y actualización de la factura
        UPDATE FACTURA
        SET SUBTOTAL = (SELECT SUM(SUBTOTAL) FROM FACTURADETALLE WHERE IDFACTURA = @IDFACTURA)
        WHERE IDFACTURA = @IDFACTURA;

        UPDATE FACTURA
        SET IVA   = SUBTOTAL * {iva / 100:.2f},
            TOTAL = SUBTOTAL + SUBTOTAL * {iva / 100:.2f} - DSCTO
        WHERE IDFACTURA = @IDFACTURA;

        SET @I = @I + 1;
    END

    PRINT 'Se generaron ' + CAST(@NUMERO_VENTAS AS VARCHAR(10)) + ' ventas.';
END
GO

EXEC SP_GENERAR_VENTAS 10;"""
    clave = f"{esquema}-ventas-{a}{b}" + ("-act" if activos else "") + ("-stock" if stock else "")
    return {"clave": clave, "esquema": esquema, "tipo": "ventas", "detalles": detalles, "iva": iva,
            "activos": activos, "stock": stock, "enunciado": "\n".join(lineas), "solucion": sol}


def _c2_trig(esquema, edad=70, pct=20, iva=15) -> dict:
    e = ESQUEMAS[esquema]
    prod, plural = e["producto"], e["plural"]
    un = "una" if NOMBRES[prod][1] == "f" else "un"
    enun = "\n".join([
        f"Crea un trigger con cursor para la actualización de precios de {un} {e['singular']}, tomando en cuenta lo "
        f"siguiente:",
        f"1. El trigger se debe activar cuando se actualice el precio de {un} {e['singular']} (tabla {prod}).",
        "2. Debe crear un cursor dentro del trigger para iterar los registros de FACTURADETALLE y FACTURA "
        f"relacionados y actualizar los totales de dichas tablas (IVA del {iva}%).",
        f"3. Si los clientes tienen una edad que supere los {edad} años se les debe otorgar un descuento del {pct}% "
        "en las facturas, solo tomando las facturas del año actual y que no tengan un descuento previo.",
        "4. Aplica TRY y CATCH para la captura de errores.",
    ])
    f_iva, f_pct = f"{iva / 100:.2f}", f"{pct / 100:.2f}"
    sol = f"""CREATE OR ALTER TRIGGER TR_ACTUALIZAR_PRECIO_{prod}
ON {prod}
AFTER UPDATE                                   -- 1. al actualizar
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT UPDATE(PRECIO) RETURN;              -- solo si se tocó el precio

    BEGIN TRY
        DECLARE @IDDETALLE INT, @IDFACTURA INT, @CANT INT, @PRECIO REAL;

        -- 2. El cursor recorre los detalles de {'las' if NOMBRES[prod][1] == 'f' else 'los'} {plural} cuyo precio cambió
        DECLARE CUR_DETALLES CURSOR LOCAL FOR
            SELECT FD.IDFACTURADETALLE, FD.IDFACTURA, FD.CANT, I.PRECIO
            FROM FACTURADETALLE FD
            INNER JOIN inserted I ON I.ID{prod} = FD.ID{prod}
            INNER JOIN deleted D  ON D.ID{prod} = I.ID{prod}
            WHERE I.PRECIO <> D.PRECIO;

        OPEN CUR_DETALLES;
        FETCH NEXT FROM CUR_DETALLES INTO @IDDETALLE, @IDFACTURA, @CANT, @PRECIO;

        WHILE @@FETCH_STATUS = 0
        BEGIN
            -- El detalle con el precio nuevo
            UPDATE FACTURADETALLE
            SET PRECIO = @PRECIO,
                SUBTOTAL = @CANT * @PRECIO
            WHERE IDFACTURADETALLE = @IDDETALLE;

            -- El subtotal de la factura
            UPDATE FACTURA
            SET SUBTOTAL = (SELECT SUM(SUBTOTAL) FROM FACTURADETALLE WHERE IDFACTURA = @IDFACTURA)
            WHERE IDFACTURA = @IDFACTURA;

            -- 3. Descuento del {pct}%: cliente de más de {edad} años, factura del año actual y sin descuento previo
            UPDATE F
            SET DSCTO = F.SUBTOTAL * {f_pct}
            FROM FACTURA F
            INNER JOIN CLIENTE C ON C.IDCLIENTE = F.IDCLIENTE
            WHERE F.IDFACTURA = @IDFACTURA
              AND DATEDIFF(YEAR, C.FECHA_NAC, GETDATE()) > {edad}
              AND YEAR(F.FECHA_REGISTRO) = YEAR(GETDATE())
              AND ISNULL(F.DSCTO, 0) = 0;

            -- IVA y total con el descuento que tenga
            UPDATE FACTURA
            SET IVA   = (SUBTOTAL - ISNULL(DSCTO, 0)) * {f_iva},
                TOTAL = (SUBTOTAL - ISNULL(DSCTO, 0)) * (1 + {f_iva})
            WHERE IDFACTURA = @IDFACTURA;

            FETCH NEXT FROM CUR_DETALLES INTO @IDDETALLE, @IDFACTURA, @CANT, @PRECIO;
        END

        CLOSE CUR_DETALLES;
        DEALLOCATE CUR_DETALLES;
    END TRY
    BEGIN CATCH
        -- 4. Si algo falla se libera el cursor y se informa el error (deshace el UPDATE del precio)
        IF CURSOR_STATUS('local', 'CUR_DETALLES') >= 0
        BEGIN
            CLOSE CUR_DETALLES;
            DEALLOCATE CUR_DETALLES;
        END
        PRINT 'Error al actualizar los totales: ' + ERROR_MESSAGE();
        THROW;                                 -- relanza el error: se deshace también el cambio de precio
    END CATCH
END
GO

-- Prueba
UPDATE {prod} SET PRECIO = PRECIO * 1.10 WHERE ID{prod} = 1;"""
    return {"clave": f"{esquema}-trigger-{edad}-{pct}", "esquema": esquema, "tipo": "trigger", "edad": edad,
            "pct": pct, "iva": iva, "enunciado": enun, "solucion": sol}


TEST6 = [
    _c2_gen("zapateria", (1, 3), (1, 5)),
    _c2_trig("zapateria", 70, 20),
    _c2_gen("floreria", (1, 3), (1, 10), activos=True),
    _c2_trig("floreria", 65, 15),
    _c2_gen("farmacia", (2, 4), (1, 3), stock=True),
    _c2_trig("farmacia", 60, 10),
    _c2_gen("zapateria", (1, 5), (1, 4), activos=True, stock=True),
]

TESTS = {
    1: {"nombre": "Test 1", "titulo": "Eliminaciones con filtros", "tema": "DML: DELETE con WHERE, IN, LIKE y BETWEEN",
        "variantes": TEST1},
    2: {"nombre": "Test 2", "titulo": "Trigger de eliminación en cascada", "tema": "Disparadores (triggers)",
        "variantes": TEST2},
    3: {"nombre": "Test 3", "titulo": "Cursor que actualiza según las ventas", "tema": "Cursores", "variantes": TEST3},
    4: {"nombre": "Test 4", "titulo": "Procedimiento con transacciones y excepciones",
        "tema": "Procedimientos, transacciones y TRY…CATCH", "variantes": TEST4},
    5: {"nombre": "Componente 1", "titulo": "Procedimiento que graba o edita / función que devuelve una tabla",
        "tema": "Procedimientos almacenados con ISNULL y funciones con valores de tabla", "variantes": TEST5},
    6: {"nombre": "Componente 2", "titulo": "Ventas aleatorias / trigger con cursor",
        "tema": "Ciclos WHILE con datos aleatorios, triggers con cursor y TRY…CATCH", "variantes": TEST6},
}


def variante(numero: int, clave: str) -> dict | None:
    for v in TESTS[numero]["variantes"]:
        if v["clave"] == clave:
            return v
    return None


# ---------------------------------------------------------------- enunciados y soluciones generadas

def enunciado(numero: int, v: dict) -> str:
    e = ESQUEMAS[v["esquema"]]
    if numero in (1, 2, 5, 6):
        return v["enunciado"]
    if numero == 3:
        fem = NOMBRES[e["producto"]][1] == "f"
        los, de_los = ("las", "de las") if fem else ("los", "de los")
        if v["accion"] == "precio":
            hacer = (f"aumentar el precio {de_los} {e['plural']} en un {v['valor']}%" if v["valor"] > 0
                     else f"disminuir el precio {de_los} {e['plural']} en un {-v['valor']}%")
        elif v["accion"] == "stock":
            hacer = f"aumentar en {v['valor']} unidades el stock {de_los} {e['plural']}"
        else:
            hacer = f"desactivar (ACTIVO = 0) {los} {e['plural']}"
        if v["metrica"] == "dinero":
            cond = f"sus totales en ventas {'superen' if v['op'] == '>' else 'sean menores a'} los {v['umbral']}$"
        else:
            cond = f"sus unidades vendidas {'superen' if v['op'] == '>' else 'sean menores a'} {v['umbral']}"
        return (f"Crea un cursor para {hacer}, pero solo {'de aquellas' if fem else 'de aquellos'} que {cond} "
                f"en el año actual.")
    # Test 4
    s = e["singular"]
    nombres = [NOMBRES[t][0] for t, _ in v["reglas"]]
    lista = ", ".join(nombres[:-1]) + " y " + nombres[-1] if len(nombres) > 1 else nombres[0]
    lineas = [
        f"Elabora un procedimiento almacenado haciendo uso del manejo de transacciones y manejo de excepciones "
        f"para poder crear un{'a' if NOMBRES[e['producto']][1] == 'f' else ''} {s}. Debe tener en cuenta lo siguiente:",
        f"1. Debe ingresar todos los campos del {s} a excepción del id ({lista} se envían por su nombre).",
        f"2. Debe crear el id del {s} dentro del procedimiento.",
        f"3. Si el código ya existe, entonces no debe registrar el {s}.",
    ]
    for i, (t, regla) in enumerate(v["reglas"], 4):
        nombre, gen = NOMBRES[t]
        if regla == "ultimo":
            lineas.append(f"{i}. Si {nombre} no existe, entonces debe seleccionar "
                          f"{'la última registrada' if gen == 'f' else 'el último registrado'}.")
        else:
            lineas.append(f"{i}. Si {nombre} no existe, entonces debe registrar "
                          f"{'una' if gen == 'f' else 'uno'} en ese momento.")
    if NOMBRES[e["producto"]][1] == "f":
        lineas = [l.replace(f"del {s}", f"de la {s}").replace(f"el {s}.", f"la {s}.") for l in lineas]
    return "\n".join(lineas)


def solucion(numero: int, v: dict) -> str:
    e = ESQUEMAS[v["esquema"]]
    if numero in (1, 5, 6):
        return v["solucion"]
    if numero == 2:
        p, h, n = v["padre"], v["hijo"], v["nieto"]
        return f"""CREATE OR ALTER TRIGGER TR_ELIMINAR_{p}
ON {p}
INSTEAD OF DELETE      -- con AFTER la clave foránea frenaría el DELETE antes de llegar al trigger
AS
BEGIN
    SET NOCOUNT ON;

    -- 1. Los registros del nivel más bajo: {n} de los {h} relacionados
    DELETE FROM {n}
    WHERE ID{h} IN (SELECT ID{h} FROM {h}
                    WHERE ID{p} IN (SELECT ID{p} FROM deleted));

    -- 2. Los registros de {h} que dependen de {p}
    DELETE FROM {h}
    WHERE ID{p} IN (SELECT ID{p} FROM deleted);

    -- 3. Por último, el propio registro de {p} (INSTEAD OF reemplaza al DELETE original)
    DELETE FROM {p}
    WHERE ID{p} IN (SELECT ID{p} FROM deleted);
END
GO

-- Prueba
DELETE FROM {p} WHERE ID{p} = 1;"""
    if numero == 3:
        prod = e["producto"]
        suma = "SUM(FD.SUBTOTAL)" if v["metrica"] == "dinero" else "SUM(FD.CANT)"
        if v["accion"] == "precio":
            factor = f"{1 + v['valor'] / 100:.2f}"
            cambio = f"SET PRECIO = PRECIO * {factor}"
        elif v["accion"] == "stock":
            cambio = f"SET STOCK = STOCK + {v['valor']}"
        else:
            cambio = "SET ACTIVO = 0"
        return f"""DECLARE @ID{prod} INT, @TOTAL REAL;

DECLARE CUR_{prod} CURSOR FOR
    SELECT FD.ID{prod}, {suma} AS TOTAL
    FROM FACTURADETALLE FD
    INNER JOIN FACTURA F ON F.IDFACTURA = FD.IDFACTURA
    WHERE YEAR(F.FECHA_REGISTRO) = YEAR(GETDATE())     -- solo el año actual
    GROUP BY FD.ID{prod}
    HAVING {suma} {v['op']} {v['umbral']};

OPEN CUR_{prod};
FETCH NEXT FROM CUR_{prod} INTO @ID{prod}, @TOTAL;

WHILE @@FETCH_STATUS = 0
BEGIN
    UPDATE {prod}
    {cambio}
    WHERE ID{prod} = @ID{prod};

    FETCH NEXT FROM CUR_{prod} INTO @ID{prod}, @TOTAL;
END

CLOSE CUR_{prod};
DEALLOCATE CUR_{prod};"""
    # Test 4
    prod = e["producto"]
    cols = e["tablas"][prod]
    fks = {c: padre for t, c, padre in e["fks"] if t == prod}
    params, valores = [], []
    for c, tipo in cols[1:]:
        if c in fks:
            params.append(f"    @{fks[c]} VARCHAR(100)")
        else:
            params.append(f"    @{c} {tipo.upper()}")
    columnas = ", ".join(c for c, _ in cols)
    for c, _ in cols:
        valores.append(f"@{c}")
    cuerpo = []
    for i, (t, regla) in enumerate(v["reglas"], 4):
        cuerpo.append(f"""
        -- {i}. {NOMBRES[t][0].capitalize()}: si no existe, {'se toma el último registrado' if regla == 'ultimo' else 'se registra en ese momento'}
        DECLARE @ID{t} INT;
        SELECT @ID{t} = ID{t} FROM {t} WHERE NOMBRE = @{t};""")
        if regla == "ultimo":
            cuerpo.append(f"""        IF @ID{t} IS NULL
            SELECT @ID{t} = MAX(ID{t}) FROM {t};""")
        else:
            cuerpo.append(f"""        IF @ID{t} IS NULL
        BEGIN
            SELECT @ID{t} = ISNULL(MAX(ID{t}), 0) + 1 FROM {t};
            INSERT INTO {t} (ID{t}, NOMBRE) VALUES (@ID{t}, @{t});
        END""")
    articulo = "la" if NOMBRES[prod][1] == "f" else "el"
    return f"""CREATE OR ALTER PROCEDURE SP_CREAR_{prod}
{(","+chr(10)).join(params)}
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRY
        BEGIN TRANSACTION;

        -- 3. Si el código ya existe no se registra: el error salta al CATCH
        IF EXISTS (SELECT 1 FROM {prod} WHERE CODIGO = @CODIGO)
            RAISERROR('El código %s ya está registrado.', 16, 1, @CODIGO);
{chr(10).join(cuerpo)}

        -- 2. El id se crea dentro del procedimiento
        DECLARE @ID{prod} INT;
        SELECT @ID{prod} = ISNULL(MAX(ID{prod}), 0) + 1 FROM {prod};

        INSERT INTO {prod} ({columnas})
        VALUES ({", ".join(valores)});

        COMMIT TRANSACTION;
        PRINT 'Se registró {articulo} {e['singular']} con el id ' + CAST(@ID{prod} AS VARCHAR(10));
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        PRINT 'No se registró: ' + ERROR_MESSAGE();
    END CATCH
END"""


# ---------------------------------------------------------------- utilidades del calificador

_CORTE = {"DELETE", "INSERT", "UPDATE", "GO", "CREATE", "ALTER", "DECLARE", "PRINT", "BEGIN", "END", "IF",
          "ELSE", "SELECT", "EXEC", "EXECUTE", "SET", "OPEN", "CLOSE", "FETCH", "DEALLOCATE", "WHILE", "COMMIT",
          "ROLLBACK", "RETURN", "THROW", "RAISERROR", "DROP", "WITH", "TRUNCATE", "MERGE"}

_PALABRAS = {"AND", "OR", "NOT", "WHERE", "SELECT", "ON", "WHEN", "THEN", "ELSE", "SET", "EXISTS", "CASE",
             "NULL", "IS", "IN", "LIKE", "BETWEEN", "FROM", "AS", "DELETED", "INSERTED", "TOP", "DISTINCT",
             "HAVING", "BY", "JOIN", "INNER", "LEFT", "RIGHT", "OUTER", "ALL", "ANY", "SOME"}


def limpiar(codigo: str) -> str:
    """Quita comentarios, corchetes y el esquema dbo; pasa todo a mayúsculas."""
    t = (codigo or "").replace("\r\n", "\n")
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    t = re.sub(r"--[^\n]*", " ", t)
    t = t.upper()
    t = re.sub(r"\[([^\]\n]*)\]", r"\1", t)
    t = re.sub(r"\bDBO\s*\.\s*", "", t)
    return t


def sin_cadenas(t: str) -> str:
    return re.sub(r"N?'(?:[^']|'')*'", "''", t)


def sentencias(t: str, palabra: str, seguir: frozenset = frozenset()) -> list[str]:
    """Cada sentencia que empieza con `palabra`, hasta el ; o la siguiente sentencia."""
    res = []
    for m in re.finditer(rf"\b{palabra}\b", t):
        antes = t[:m.start()]
        if re.search(r"(\bOF|\bFOR|\bAFTER|\bON|,)\s*$", antes):
            continue  # INSTEAD OF DELETE, FOR UPDATE, ON DELETE CASCADE...
        i, nivel, fin = m.end(), 0, len(t)
        for tk in re.finditer(r"\(|\)|;|\b[A-Z_]+\b", t[i:]):
            s = tk.group()
            if s == "(":
                nivel += 1
            elif s == ")":
                nivel -= 1
                if nivel < 0:
                    fin = i + tk.start()
                    break
            elif nivel == 0 and (s == ";" or (s in _CORTE and s not in seguir)):
                fin = i + tk.start()
                break
        res.append(t[m.start():fin].strip())
    return res


def objetivo(sent: str, palabra: str, tablas) -> str | None:
    """Tabla sobre la que actúa un DELETE o UPDATE (resuelve `DELETE alias FROM tabla alias`)."""
    if palabra == "DELETE":
        m = re.match(r"DELETE\s+(?:TOP\s*\([^)]*\)\s*(?:PERCENT\s+)?)?(?:FROM\s+)?(\w+)", sent)
    else:
        m = re.match(r"UPDATE\s+(?:TOP\s*\([^)]*\)\s*)?(\w+)", sent)
    if not m:
        return None
    nombre = m.group(1)
    if nombre in tablas:
        return nombre
    for t, alias in re.findall(r"(?=\b(\w+)\s+(?:AS\s+)?(\w+)\b)", sent[m.end():]):
        if alias == nombre and t in tablas:
            return t
    return nombre


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def evaluar(expr: str) -> float | None:
    """Evalúa una expresión aritmética sencilla (solo números y + - * /)."""
    if not re.fullmatch(r"[\d.\s+\-*/()]+", expr or ""):
        return None
    try:
        arbol = ast.parse(expr.strip(), mode="eval")
    except SyntaxError:
        return None

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError

    try:
        return ev(arbol)
    except (ValueError, ZeroDivisionError):
        return None


def _c(criterio: str, puntos: float, ganados: float, comentario: str) -> dict:
    ganados = round(max(0.0, min(puntos, ganados)), 2)
    estado = "correcta" if ganados >= puntos - 1e-9 else ("parcial" if ganados > 0 else "incorrecta")
    return {"criterio": criterio, "puntos": puntos, "ganados": ganados, "estado": estado, "comentario": comentario}


def _lista(nombres) -> str:
    nombres = list(nombres)
    return ", ".join(nombres[:-1]) + " y " + nombres[-1] if len(nombres) > 1 else (nombres[0] if nombres else "")


# ---------------------------------------------------------------- calificadores

def _calificar_1(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    tablas = e["tablas"]
    columnas = {c for cols in tablas.values() for c, _ in cols}
    hijos: dict[str, set] = {}
    for hijo, _, padre in e["fks"]:
        hijos.setdefault(padre, set()).add(hijo)
    deletes = [(objetivo(s, "DELETE", tablas), s) for s in sentencias(t, "DELETE")]
    res = []

    n = len(deletes)
    res.append(_c("Escribe 3 sentencias DELETE", 2, 2 * min(n, 3) / 3,
                  f"Encontré {n} {'sentencia DELETE' if n == 1 else 'sentencias DELETE'}." if n != 3 else
                  "Tiene las 3 eliminaciones."))
    if not deletes:
        res.append(_c("Cada DELETE filtra con WHERE", 2, 0, "Sin sentencias DELETE no hay filtros que revisar."))
        res.append(_c("Las tablas existen en el diagrama", 1.5, 0, "—"))
        res.append(_c("Las columnas de los filtros existen", 1.5, 0, "—"))
        res.append(_c(f"Usa {_lista(v['ops'])}", 2, 0, "—"))
        res.append(_c("Respeta las claves foráneas", 1, 0, "—"))
        return res

    sin_where = [o for o, s in deletes if not re.search(r"\bWHERE\b", s)]
    con_where = n - len(sin_where)
    res.append(_c("Cada DELETE filtra con WHERE", 2, 2 * con_where / n,
                  "Todas las eliminaciones tienen WHERE." if not sin_where else
                  f"El DELETE sobre {_lista(o or '?' for o in sin_where)} no tiene WHERE: borraría todos los "
                  f"registros de la tabla."))

    malas = [o for o, _ in deletes if o not in tablas]
    res.append(_c("Las tablas existen en el diagrama", 1.5, 1.5 * (n - len(malas)) / n,
                  "Todas las tablas existen." if not malas else
                  f"{_lista(o or '?' for o in malas)} no {'es una tabla' if len(malas) == 1 else 'son tablas'} "
                  f"del diagrama. Las tablas son: {_lista(tablas)}."))

    usadas, desconocidas = set(), set()
    patron = (r"(?<![@\w.])(?:\w+\s*\.\s*)?([A-Z_][A-Z0-9_]*)\s*(?:=|<>|!=|>=|<=|>|<|\bNOT\s+IN\b|\bIN\b|"
              r"\bNOT\s+LIKE\b|\bLIKE\b|\bNOT\s+BETWEEN\b|\bBETWEEN\b|\bIS\b)")
    for _, s in deletes:
        w = re.search(r"\bWHERE\b", s)
        if not w:
            continue
        for col in re.findall(patron, s[w.end():]):
            if col in _PALABRAS:
                continue
            usadas.add(col)
            if col not in columnas:
                desconocidas.add(col)
    if not usadas:
        res.append(_c("Las columnas de los filtros existen", 1.5, 0,
                      "No encontré comparaciones del tipo `COLUMNA = valor` en los WHERE."))
    else:
        res.append(_c("Las columnas de los filtros existen", 1.5, 1.5 * (len(usadas) - len(desconocidas)) / len(usadas),
                      "Las columnas de los filtros existen en el diagrama." if not desconocidas else
                      f"{_lista(sorted(desconocidas))} no {'existe' if len(desconocidas) == 1 else 'existen'} en "
                      f"el diagrama. Revisa los nombres exactos de las columnas."))

    hallados, notas = [], []
    for op in v["ops"]:
        if op == "IN":
            ok = any(re.search(r"\bIN\s*\(", s) for _, s in deletes)
        elif op == "LIKE":
            ok = any(re.search(r"\bLIKE\b", s) for _, s in deletes)
            if ok and not re.search(r"\bLIKE\s+N?'[^']*[%_\[]", crudo) and not re.search(r"\bLIKE\s+(@|'%'\s*\+)", crudo):
                notas.append("el LIKE no usa comodines (% o _), así que equivale a un =")
        else:
            ok = any(re.search(r"\bBETWEEN\b.+?\bAND\b", s, re.S) for _, s in deletes)
        hallados.append(ok)
    faltan = [op for op, ok in zip(v["ops"], hallados) if not ok]
    puntos_ops = 2 * sum(hallados) / len(v["ops"]) - (0.5 if notas else 0)
    texto = f"Usa {_lista(v['ops'])}." if not faltan else f"Falta usar {_lista(faltan)} en los filtros."
    if notas:
        texto += " Ojo: " + "; ".join(notas) + "."
    res.append(_c(f"Usa {_lista(v['ops'])}", 2, puntos_ops, texto))

    problemas, borradas = [], []
    for o, s in deletes:
        pendientes = [h for h in hijos.get(o, ()) if h not in borradas and not re.search(rf"\b{h}\b", s)]
        if pendientes:
            problemas.append(f"antes de borrar de {o} hay que borrar (o excluir con NOT IN) sus registros "
                             f"relacionados en {_lista(pendientes)}; si no, SQL Server rechaza el DELETE por la "
                             f"clave foránea")
        borradas.append(o)
    res.append(_c("Respeta las claves foráneas", 1, 0 if problemas else 1,
                  "El orden respeta las relaciones: primero los hijos, luego los padres." if not problemas else
                  problemas[0][:1].upper() + problemas[0][1:] + "."))

    if v.get("tablas"):
        objetivos = [o for o, _ in deletes]
        faltan_t = [x for x in v["tablas"] if x not in objetivos]
        if faltan_t:
            res[0]["comentario"] += (f" El enunciado pide eliminar en {_lista(v['tablas'])}; "
                                     f"no encontré el DELETE de {_lista(faltan_t)}.")
            res[0]["ganados"] = round(res[0]["ganados"] * (1 - len(faltan_t) / len(v["tablas"])), 2)
            res[0]["estado"] = "parcial" if res[0]["ganados"] > 0 else "incorrecta"
    return res


def _calificar_2(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    p, h, n = v["padre"], v["hijo"], v["nieto"]
    res = []
    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?TRIGGER\s+[\w.]+\s+ON\s+(\w+)", t)
    if m and m.group(1) == p:
        res.append(_c(f"Crea el trigger sobre {p}", 1.5, 1.5, f"El trigger está definido ON {p}."))
    elif m:
        res.append(_c(f"Crea el trigger sobre {p}", 1.5, 0.5,
                      f"El trigger está sobre {m.group(1)}, pero el enunciado pide que se dispare al eliminar en {p}."))
    else:
        res.append(_c(f"Crea el trigger sobre {p}", 1.5, 0,
                      "No encontré `CREATE TRIGGER nombre ON tabla`."))

    tipo = re.search(r"\bTRIGGER\s+[\w.]+\s+ON\s+\w+\s+(INSTEAD\s+OF|AFTER|FOR)\s+([A-Z ,]+?)\s+AS\b", t)
    es_instead = bool(tipo and tipo.group(1).startswith("INSTEAD") and "DELETE" in tipo.group(2))
    if es_instead:
        res.append(_c("Se dispara con INSTEAD OF DELETE", 2, 2, "Correcto: INSTEAD OF DELETE."))
    elif tipo and "DELETE" in tipo.group(2):
        res.append(_c("Se dispara con INSTEAD OF DELETE", 2, 0.5,
                      f"Usaste {tipo.group(1)} DELETE. Un trigger AFTER se ejecuta después de que el DELETE pasa "
                      f"las restricciones: si {p} tiene registros en {h}, la clave foránea rechaza la eliminación y el "
                      f"trigger nunca llega a correr. Para borrar en cascada hace falta INSTEAD OF DELETE."))
    else:
        res.append(_c("Se dispara con INSTEAD OF DELETE", 2, 0,
                      "No encontré el evento del trigger: debe ser `INSTEAD OF DELETE`."))

    res.append(_c("Usa la tabla deleted", 1, 1 if re.search(r"\bDELETED\b", t) else 0,
                  "Toma los registros eliminados de la tabla virtual deleted." if re.search(r"\bDELETED\b", t) else
                  f"Los {p} que se están eliminando están en la tabla virtual `deleted`: hay que usarla para saber "
                  f"qué registros borrar."))

    deletes = [(objetivo(s, "DELETE", e["tablas"]), s) for s in sentencias(t, "DELETE")]
    pos = {}
    for i, (o, s) in enumerate(deletes):
        pos.setdefault(o, (i, s))

    def revisar(tabla, puntos, enlace, nombre):
        if tabla not in pos:
            return _c(nombre, puntos, 0, f"No encontré el DELETE sobre {tabla}.")
        s = pos[tabla][1]
        if not re.search(r"\bDELETED\b", s):
            return _c(nombre, puntos, puntos / 2,
                      f"Hay un DELETE sobre {tabla}, pero no se relaciona con deleted: borraría registros que no "
                      f"tienen que ver con {p} eliminado.")
        if enlace and not re.search(rf"\b{enlace}\b", s):
            return _c(nombre, puntos, puntos / 2,
                      f"El DELETE sobre {tabla} usa deleted, pero no lo relaciona por {enlace}.")
        return _c(nombre, puntos, puntos, f"Elimina los registros de {tabla} relacionados.")

    res.append(revisar(n, 1.5, f"ID{h}", f"Elimina los registros de {n}"))
    res.append(revisar(h, 1.5, f"ID{p}", f"Elimina los registros de {h}"))
    if es_instead:
        res.append(revisar(p, 1, f"ID{p}", f"Elimina el registro de {p}"))
        if p not in pos:
            res[-1]["comentario"] += " Con INSTEAD OF, el DELETE original no se ejecuta: el trigger tiene que borrarlo."
    else:
        res.append(_c(f"Elimina el registro de {p}", 1, 0.5 if p in pos else 0,
                      "Con un trigger INSTEAD OF hay que borrar al final el propio registro."))

    orden = [pos[x][0] for x in (n, h, p) if x in pos]
    if len(orden) >= 2 and orden == sorted(orden):
        res.append(_c("Borra en orden: nieto, hijo, padre", 1, 1 if len(orden) == 3 else 0.5,
                      f"El orden es {n} → {h} → {p}." if len(orden) == 3 else "El orden de lo que hay es correcto."))
    elif len(orden) >= 2:
        res.append(_c("Borra en orden: nieto, hijo, padre", 1, 0,
                      f"Hay que borrar primero {n}, luego {h} y al final {p}: si borras un padre antes que sus "
                      f"hijos, la clave foránea lo impide."))
    else:
        res.append(_c("Borra en orden: nieto, hijo, padre", 1, 0, "No hay suficientes DELETE para revisar el orden."))

    escalar = re.search(r"SELECT\s+@\w+\s*=\s*[\w.]+\s+FROM\s+DELETED", t)
    conjunto = re.search(r"\bIN\s*\(\s*SELECT\b[^()]*\bDELETED\b|\bJOIN\s+DELETED\b|\bEXISTS\s*\(", t)
    if escalar:
        res.append(_c("Funciona si se eliminan varios registros", 0.5, 0,
                      "Guardas el id de deleted en una variable: si el DELETE borra varios registros a la vez, solo "
                      "se procesa uno. Usa `IN (SELECT ... FROM deleted)` o un JOIN con deleted."))
    else:
        res.append(_c("Funciona si se eliminan varios registros", 0.5, 0.5 if conjunto else 0,
                      "Usa deleted como conjunto (IN o JOIN), así funciona con varios registros." if conjunto else
                      "Relaciona los DELETE con `IN (SELECT ... FROM deleted)` o con un JOIN a deleted."))
    return res


def _calificar_3(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    prod = e["producto"]
    res = []
    res.append(_c("Declara las variables", 1, 1 if re.search(r"\bDECLARE\s+@\w+", t) else 0,
                  "Declara las variables donde el cursor deja cada fila." if re.search(r"\bDECLARE\s+@\w+", t) else
                  "Faltan las variables (`DECLARE @ID... INT`) que reciben cada fila del cursor."))

    m = re.search(r"\bDECLARE\s+(\w+)\s+(?:CURSOR\b[A-Z_\s]*?\bFOR|INSENSITIVE\s+CURSOR\s+FOR|SCROLL\s+CURSOR\s+FOR)\s+(SELECT\b.*?)(?=\bOPEN\b|$)",
                  t, re.S)
    cursor = m.group(1) if m else None
    consulta = m.group(2) if m else ""
    res.append(_c("Declara el cursor con su consulta", 1.5, 1.5 if m else 0,
                  f"Cursor {cursor} declarado." if m else "No encontré `DECLARE nombre CURSOR FOR SELECT ...`."))

    tiene_fd = bool(re.search(r"\bFACTURADETALLE\b", consulta))
    tiene_f = bool(re.search(r"\bFACTURA\b", consulta))
    res.append(_c("La consulta une FACTURADETALLE con FACTURA", 1.5, 0.75 * tiene_fd + 0.75 * tiene_f,
                  "Une las ventas (FACTURADETALLE) con FACTURA, que tiene la fecha." if tiene_fd and tiene_f else
                  "Las ventas están en FACTURADETALLE y la fecha de la venta en FACTURA: la consulta del cursor "
                  "necesita las dos (con un JOIN por IDFACTURA)."))

    anio = date.today().year
    if re.search(r"FECHA_REGISTRO", consulta) and re.search(r"\b(YEAR|DATEPART)\s*\(", consulta) and \
            re.search(r"\b(GETDATE|SYSDATETIME|CURRENT_TIMESTAMP)\b", consulta):
        res.append(_c("Filtra el año actual", 1, 1, "Compara el año de FECHA_REGISTRO con el de GETDATE()."))
    elif re.search(r"FECHA_REGISTRO", consulta) and re.search(rf"\b{anio}\b", consulta):
        res.append(_c("Filtra el año actual", 1, 0.5,
                      f"Escribiste el año {anio} fijo: el próximo año dejará de funcionar. Usa "
                      f"`YEAR(F.FECHA_REGISTRO) = YEAR(GETDATE())`."))
    else:
        res.append(_c("Filtra el año actual", 1, 0,
                      "Falta filtrar las ventas del año actual: `WHERE YEAR(F.FECHA_REGISTRO) = YEAR(GETDATE())`."))

    hv = re.search(r"\bHAVING\s+SUM\s*\((.*?)\)\s*(>=|>|<=|<|=)\s*([\d.]+)", consulta, re.S)
    gb = re.search(r"\bGROUP\s+BY\b", consulta)
    if gb and hv:
        dentro, op, num = hv.group(1), hv.group(2), hv.group(3)
        if v["metrica"] == "dinero":
            metrica_ok = "SUBTOTAL" in dentro or ("CANT" in dentro and "PRECIO" in dentro)
            que = "el total vendido: SUM(SUBTOTAL) o SUM(CANT * PRECIO)"
        else:
            metrica_ok = "CANT" in dentro and "PRECIO" not in dentro
            que = "las unidades vendidas: SUM(CANT)"
        try:
            num_ok = abs(float(num) - v["umbral"]) < 1e-6
        except ValueError:
            num_ok = False
        op_ok = op == v["op"]
        ganados = 0.75 + 0.75 * (metrica_ok and num_ok and op_ok)
        if metrica_ok and num_ok and op_ok:
            texto = f"Agrupa por {e['singular']} y filtra con HAVING SUM(...) {v['op']} {v['umbral']}."
        else:
            fallas = []
            if not metrica_ok:
                fallas.append(f"hay que sumar {que}")
            if not op_ok or not num_ok:
                fallas.append(f"la condición debe ser {v['op']} {v['umbral']}")
            texto = "Usa GROUP BY y HAVING, pero " + " y ".join(fallas) + "."
        res.append(_c("Agrupa y filtra el total con HAVING", 1.5, ganados, texto))
    elif re.search(r"\bWHERE\b[^;]*\bSUM\s*\(", consulta):
        res.append(_c("Agrupa y filtra el total con HAVING", 1.5, 0.25,
                      "Una función de agregado (SUM) no puede ir en el WHERE: va en HAVING, después del GROUP BY."))
    else:
        res.append(_c("Agrupa y filtra el total con HAVING", 1.5, 0.5 if gb else 0,
                      f"Hay que agrupar por {e['singular']} (GROUP BY) y quedarse con los que cumplen la condición "
                      f"con `HAVING SUM(...) {v['op']} {v['umbral']}`."))

    abre = bool(cursor and re.search(rf"\bOPEN\s+{cursor}\b", t))
    fetch = len(re.findall(rf"\bFETCH\s+(?:NEXT\s+)?FROM\s+{cursor}\s+INTO\b", t)) if cursor else 0
    texto = []
    if not abre:
        texto.append("falta `OPEN` del cursor")
    if fetch == 0:
        texto.append("falta `FETCH NEXT FROM cursor INTO @variables`")
    elif fetch == 1:
        texto.append("hay un solo FETCH: también va uno al final del WHILE, si no el ciclo nunca termina")
    res.append(_c("Abre el cursor y lee con FETCH", 1, 0.5 * abre + (0.5 if fetch >= 2 else 0.25 if fetch == 1 else 0),
                  "Abre el cursor y hace FETCH antes y dentro del ciclo." if not texto else
                  texto[0][:1].upper() + "; ".join(texto)[1:] + "."))

    w = re.search(r"\bWHILE\s+@@FETCH_STATUS\s*=\s*0\b", t)
    res.append(_c("Recorre con WHILE @@FETCH_STATUS = 0", 1, 1 if w else 0,
                  "El ciclo se repite mientras haya filas." if w else
                  "El ciclo debe ser `WHILE @@FETCH_STATUS = 0`."))

    updates = [(objetivo(s, "UPDATE", e["tablas"]), s) for s in sentencias(t, "UPDATE", frozenset({"SET"}))]
    updates = [(o, s) for o, s in updates if o == prod]
    if not updates:
        res.append(_c(f"Actualiza {prod} correctamente", 1, 0, f"No encontré el `UPDATE {prod} SET ...`."))
    else:
        s = updates[0][1]
        col = {"precio": "PRECIO", "stock": "STOCK", "activo": "ACTIVO"}[v["accion"]]
        sm = re.search(rf"\bSET\b.*?(?:\w+\.)?{col}\s*=\s*(.+?)(?=,\s*\w+\s*=|\bWHERE\b|\bFROM\b|$)", s, re.S)
        set_ok, set_txt = 0.0, ""
        if sm:
            expr = re.sub(rf"(?:\w+\s*\.\s*)?\b{col}\b", "100", sm.group(1))
            valor = evaluar(expr)
            if v["accion"] == "precio":
                esperado = 100 * (1 + v["valor"] / 100)
            elif v["accion"] == "stock":
                esperado = 100 + v["valor"]
            else:
                esperado = 0
            if valor is None:
                set_ok, set_txt = 0.25, f"no pude comprobar el cálculo de {col} (usa una expresión directa, p. ej. {col} * 1.30)"
            elif abs(valor - esperado) < 0.01:
                set_ok = 0.5
            else:
                set_txt = f"el cálculo de {col} no da lo pedido"
        else:
            set_txt = f"el UPDATE no cambia la columna {col}"
        where_ok = bool(re.search(r"\bWHERE\b.*(@\w+|\bCURRENT\s+OF\b)", s, re.S))
        if not where_ok:
            set_txt = (set_txt + "; " if set_txt else "") + \
                f"el UPDATE debe filtrar con la variable del cursor (`WHERE ID{prod} = @ID{prod}`), si no cambia todos"
        res.append(_c(f"Actualiza {prod} correctamente", 1, set_ok + 0.5 * where_ok,
                      "Actualiza solo el registro de la fila actual del cursor." if not set_txt else
                      set_txt[:1].upper() + set_txt[1:] + "."))

    cierra = bool(cursor and re.search(rf"\bCLOSE\s+{cursor}\b", t))
    libera = bool(cursor and re.search(rf"\bDEALLOCATE\s+{cursor}\b", t))
    res.append(_c("Cierra y libera el cursor", 0.5, 0.25 * cierra + 0.25 * libera,
                  "CLOSE y DEALLOCATE al final." if cierra and libera else
                  "Al terminar hay que cerrar el cursor (`CLOSE`) y liberarlo (`DEALLOCATE`)."))
    return res


def _calificar_4(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    prod = e["producto"]
    res = []
    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\s+[\w.]+(.*?)\bAS\b", t, re.S)
    cabecera = m.group(1) if m else ""
    params = re.findall(r"@\w+", cabecera)
    esperados = len(e["tablas"][prod]) - 1
    if m and len(params) >= esperados - 1:
        res.append(_c("Crea el procedimiento con sus parámetros", 1, 1, f"Recibe {len(params)} parámetros."))
    elif m:
        res.append(_c("Crea el procedimiento con sus parámetros", 1, 0.5,
                      f"Recibe {len(params)} parámetros; debe recibir todos los campos excepto el id "
                      f"({esperados} en total)."))
    else:
        res.append(_c("Crea el procedimiento con sus parámetros", 1, 0,
                      "No encontré `CREATE PROCEDURE nombre @parametros AS`."))

    con_id = [x for x in params if x == f"@ID{prod}"]
    ids_fk = [x for x in params if x in {f"@ID{tb}" for tb, _ in v["reglas"]}]
    texto = []
    if con_id:
        texto.append(f"no debe recibir @ID{prod}: el id se crea dentro del procedimiento")
    if ids_fk:
        texto.append(f"{_lista(ids_fk)} debe{'n' if len(ids_fk) > 1 else ''} recibirse por nombre, no por id")
    res.append(_c("No recibe el id y usa nombres", 1, (0 if con_id else 0.5) + (0 if ids_fk else 0.5),
                  "No recibe el id y las tablas relacionadas llegan por nombre." if not texto else
                  texto[0][:1].upper() + "; ".join(texto)[1:] + "."))

    tc = [bool(re.search(x, t)) for x in (r"\bBEGIN\s+TRY\b", r"\bEND\s+TRY\b", r"\bBEGIN\s+CATCH\b", r"\bEND\s+CATCH\b")]
    res.append(_c("Maneja excepciones con TRY…CATCH", 1.5, 1.5 if all(tc) else (0.75 if any(tc) else 0),
                  "BEGIN TRY … END TRY BEGIN CATCH … END CATCH." if all(tc) else
                  "El manejo de excepciones necesita los cuatro bloques: BEGIN TRY, END TRY, BEGIN CATCH, END CATCH."))

    begin = bool(re.search(r"\bBEGIN\s+TRAN(SACTION)?\b", t))
    commit = bool(re.search(r"\bCOMMIT\b", t))
    catch = re.search(r"\bBEGIN\s+CATCH\b(.*?)(\bEND\s+CATCH\b|$)", t, re.S)
    rollback = bool(catch and re.search(r"\bROLLBACK\b", catch.group(1)))
    fallas = []
    if not begin:
        fallas.append("falta BEGIN TRANSACTION")
    if not commit:
        fallas.append("falta COMMIT al terminar bien")
    if not rollback:
        fallas.append("falta ROLLBACK dentro del CATCH, para deshacer si algo falla")
    res.append(_c("Usa la transacción: BEGIN, COMMIT y ROLLBACK", 1.5, 0.5 * (begin + commit + rollback),
                  "Abre la transacción, la confirma con COMMIT y la deshace con ROLLBACK en el CATCH." if not fallas
                  else fallas[0][:1].upper() + "; ".join(fallas)[1:] + "."))

    gen = re.search(rf"\bMAX\s*\(\s*(?:\w+\.)?ID{prod}\s*\)", t) or \
        re.search(rf"\bTOP\s*\(?\s*1\s*\)?\s*(?:\w+\.)?ID{prod}\b.*?\bORDER\s+BY\s+(?:\w+\.)?ID{prod}\s+DESC", t, re.S)
    res.append(_c(f"Genera el id de {prod}", 1, 1 if gen else 0,
                  f"Calcula el nuevo id con MAX(ID{prod}) + 1." if gen else
                  f"El id se crea dentro del procedimiento: `SELECT @ID{prod} = ISNULL(MAX(ID{prod}), 0) + 1 FROM {prod}`."))

    cod = re.search(rf"\b{prod}\b[^;]{{0,250}}?\bCODIGO\s*=\s*@\w+", t, re.S) and \
        re.search(r"\b(EXISTS|COUNT)\s*\(", t)
    res.append(_c("No registra si el código ya existe", 1, 1 if cod else 0,
                  "Comprueba el código con EXISTS antes de insertar." if cod else
                  f"Falta validar el código: `IF EXISTS (SELECT 1 FROM {prod} WHERE CODIGO = @CODIGO)` y no insertar."))

    por_regla = 2 / len(v["reglas"])
    for tb, regla in v["reglas"]:
        nombre = NOMBRES[tb][0]
        busca = bool(re.search(rf"\bFROM\s+{tb}\b.{{0,250}}?\bNOMBRE\s*=\s*@\w+", t, re.S) or
                     re.search(rf"\bNOMBRE\s*=\s*@\w+.{{0,80}}?\bFROM\s+{tb}\b", t, re.S))
        inserta = bool(re.search(rf"\bINSERT\s+(?:INTO\s+)?{tb}\b", t))
        ultimo = bool(re.search(rf"\bMAX\s*\(\s*(?:\w+\.)?ID{tb}\s*\)", t) or
                      re.search(rf"\bORDER\s+BY\s+(?:\w+\.)?ID{tb}\s+DESC", t))
        if regla == "ultimo":
            ganados = por_regla / 2 * busca + por_regla / 2 * ultimo
            if inserta:
                ganados -= por_regla / 4
            faltan = []
            if not busca:
                faltan.append(f"buscar {nombre} por su nombre (`WHERE NOMBRE = @...`)")
            if not ultimo:
                faltan.append(f"si no existe, tomar el último: `SELECT @ID{tb} = MAX(ID{tb}) FROM {tb}`")
            if inserta:
                faltan.append(f"aquí no se registra {nombre}: se toma el último")
            res.append(_c(f"Si {nombre} no existe, toma {'la última' if NOMBRES[tb][1] == 'f' else 'el último'}",
                          por_regla, ganados,
                          "Busca por nombre y, si no existe, toma el último registrado." if not faltan else
                          "Falta " + "; ".join(faltan) + "." if not inserta or len(faltan) > 1 else
                          faltan[0][:1].upper() + faltan[0][1:] + "."))
        else:
            lo = "la" if NOMBRES[tb][1] == "f" else "lo"
            ganados = por_regla / 2 * busca + por_regla / 2 * inserta
            faltan = []
            if not busca:
                faltan.append(f"buscar {nombre} por su nombre (`WHERE NOMBRE = @...`)")
            if not inserta:
                faltan.append(f"si no existe, registrar{lo} con `INSERT INTO {tb}`")
            res.append(_c(f"Si {nombre} no existe, {lo} registra", por_regla, ganados,
                          f"Busca por nombre y, si no existe, {lo} registra." if not faltan else
                          "Falta " + "; ".join(faltan) + "."))

    ins = bool(re.search(rf"\bINSERT\s+(?:INTO\s+)?{prod}\b", t))
    res.append(_c(f"Inserta en {prod}", 1, 1 if ins else 0,
                  f"Registra el {e['singular']} con INSERT INTO {prod}." if ins else
                  f"Falta el `INSERT INTO {prod} (...) VALUES (...)`."))
    return res


def _texto(fallas: list[str], ok: str) -> str:
    if not fallas:
        return ok
    s = "; ".join(fallas)
    return s[:1].upper() + s[1:] + "."


def _porcentaje(t: str, pct: int) -> bool:
    """¿Aparece el porcentaje en alguna forma: 0.20, .2, 20/100, 0.80 (1 - 20%) o 1.20?"""
    d = f"{pct / 100:.4f}".rstrip("0").split(".")[1]
    c = f"{(100 - pct) / 100:.4f}".rstrip("0").split(".")[1]
    return any(re.search(p, t) for p in (rf"(?<![\d.])0?\.{d}0*(?!\d)", rf"(?<![\d.]){pct}(?:\.0+)?\s*/\s*100(?!\d)",
                                         rf"(?<![\d.])0?\.{c}0*(?!\d)", rf"(?<![\d.])1\.{d}0*(?!\d)"))


def _anio_igual(t: str, col: str, otro: str) -> bool:
    """YEAR(col) = otro, o al revés (también con DATEPART)."""
    anio = rf"(?:YEAR\s*\(\s*(?:\w+\.)?{col}\s*\)|DATEPART\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*(?:\w+\.)?{col}\s*\))"
    return bool(re.search(rf"{anio}\s*=\s*{otro}", t) or re.search(rf"{otro}\s*=\s*{anio}", t))


_AHORA = r"(?:YEAR\s*\(\s*(?:GETDATE|SYSDATETIME)\s*\(\s*\)\s*\)|DATEPART\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*(?:GETDATE|SYSDATETIME)\s*\(\s*\)\s*\))"
_AZAR = r"\b(?:RAND|NEWID|CHECKSUM|CRYPT_GEN_RANDOM)\s*\("


def _cursor(t: str) -> tuple[str | None, str]:
    m = re.search(r"\bDECLARE\s+(\w+)\s+(?:INSENSITIVE\s+|SCROLL\s+)?CURSOR\b[A-Z_\s]*?\bFOR\s+(SELECT\b.*?)(?=\bOPEN\b|$)",
                  t, re.S)
    return (m.group(1), m.group(2)) if m else (None, "")


def _calificar_5(v: dict, crudo: str, t: str) -> list[dict]:
    return _calificar_5_sp(v, crudo, t) if v["tipo"] == "sp" else _calificar_5_fn(v, crudo, t)


def _calificar_5_sp(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    tb, k = v["tabla"], v["unica"]
    cols = e["tablas"][tb]
    idc = cols[0][0]
    res = []

    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\s+[\w.]+(.*?)\bAS\b", t, re.S)
    params = re.findall(r"@\w+", m.group(1)) if m else []
    esperados = len(cols) - 1
    if not m:
        res.append(_c("Crea el procedimiento con sus parámetros", 1.5, 0,
                      "No encontré `CREATE PROCEDURE nombre @parametros AS`."))
    else:
        fallas, ganados = [], 1.5
        if f"@{idc}" in params:
            fallas.append(f"no debe recibir @{idc}: el id se genera dentro del procedimiento")
            ganados -= 0.75
        faltan = [f"@{c}" for c, _ in cols[1:] if f"@{c}" not in params]
        if len(faltan) > 1 or len(params) < esperados - 1:
            fallas.append(f"debe recibir todos los campos excepto el id ({esperados}); "
                          f"faltan {_lista(faltan) or 'parámetros'}")
            ganados -= 0.75
        res.append(_c("Crea el procedimiento con sus parámetros", 1.5, ganados,
                      _texto(fallas, f"Recibe los {esperados} campos sin el id.")))

    if re.search(rf"\bISNULL\s*\(\s*MAX\s*\(\s*(?:\w+\.)?{idc}\s*\)", t):
        res.append(_c("Genera el id con ISNULL(MAX(...)) + 1", 2, 2,
                      f"Con la tabla vacía MAX({idc}) da NULL y ISNULL lo convierte en 0."))
    elif re.search(rf"\b(?:COALESCE)\s*\(\s*MAX\s*\(\s*(?:\w+\.)?{idc}\s*\)", t):
        res.append(_c("Genera el id con ISNULL(MAX(...)) + 1", 2, 1.5,
                      "COALESCE funciona igual, pero el enunciado pide usar ISNULL."))
    elif re.search(rf"\bMAX\s*\(\s*(?:\w+\.)?{idc}\s*\)", t):
        res.append(_c("Genera el id con ISNULL(MAX(...)) + 1", 2, 1,
                      f"Usas MAX({idc}) + 1, pero con la tabla vacía MAX devuelve NULL y NULL + 1 sigue siendo "
                      f"NULL: `SELECT @{idc} = ISNULL(MAX({idc}), 0) + 1 FROM {tb}`."))
    else:
        res.append(_c("Genera el id con ISNULL(MAX(...)) + 1", 2, 0,
                      f"El id se genera dentro del procedimiento: `SELECT @{idc} = ISNULL(MAX({idc}), 0) + 1 FROM {tb}`."))

    busca = re.search(rf"\bFROM\s+{tb}\b[^;]{{0,200}}?\b(?:\w+\.)?{k}\s*=\s*@\w+", t, re.S)
    condicion = re.search(r"\bIF\b", t) and (re.search(r"\bEXISTS\s*\(", t) or re.search(r"\bCOUNT\s*\(", t) or
                                             re.search(r"\bIS\s+(?:NOT\s+)?NULL\b", t))
    res.append(_c(f"Comprueba si {k} ya existe", 2, (1 if busca else 0) + (1 if busca and condicion else 0),
                  f"Busca {k} y decide con IF si graba o edita." if busca and condicion else
                  f"Buscas {k}, pero falta decidir con `IF EXISTS (...)` si se graba o se edita." if busca else
                  f"Falta comprobar {k}: `IF EXISTS (SELECT 1 FROM {tb} WHERE {k} = @{k})`."))

    ins = bool(re.search(rf"\bINSERT\s+(?:INTO\s+)?{tb}\b", t))
    res.append(_c(f"Graba con INSERT INTO {tb}", 1.5, 1.5 if ins else 0,
                  f"Graba el registro nuevo con INSERT INTO {tb}." if ins else
                  f"Falta el `INSERT INTO {tb} (...) VALUES (...)` para cuando {k} no existe."))

    ups = [s for o, s in ((objetivo(s, "UPDATE", e["tablas"]), s) for s in sentencias(t, "UPDATE", frozenset({"SET"})))
           if o == tb]
    if not ups:
        res.append(_c("Si ya existe, actualiza los datos", 1.5, 0,
                      f"Cuando {k} ya existe hay que actualizar: `UPDATE {tb} SET ... WHERE {k} = @{k}`."))
    else:
        filtra = any(re.search(rf"\bWHERE\b.*\b(?:{k}|{idc})\s*=\s*@\w+", s, re.S) for s in ups)
        res.append(_c("Si ya existe, actualiza los datos", 1.5, 1.5 if filtra else 0.75,
                      f"Actualiza el registro con UPDATE {tb} ... WHERE {k} = @{k}." if filtra else
                      f"El UPDATE no filtra por {k}: cambiaría todos los registros de {tb}."))

    graba = bool(re.search(r"'[^']*\bGRABADO\b[^']*'", crudo))
    edita = bool(re.search(r"'[^']*\bEDITADO\b[^']*'", crudo))
    faltan = [x for x, ok in (("GRABADO", graba), ("EDITADO", edita)) if not ok]
    res.append(_c("Muestra GRABADO o EDITADO", 1.5, 0.75 * graba + 0.75 * edita,
                  "Muestra GRABADO al insertar y EDITADO al actualizar." if not faltan else
                  f"Falta el mensaje {_lista(repr(x) for x in faltan)} (con PRINT o SELECT)."))
    return res


def _calificar_5_fn(v: dict, crudo: str, t: str) -> list[dict]:
    res = []
    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?FUNCTION\s+[\w.]+\s*\((.*?)\)\s*RETURNS\b", t, re.S)
    params = re.findall(r"@\w+\s+(?:INT|SMALLINT|BIGINT|NUMERIC|DECIMAL)", m.group(1)) if m else []
    if m and params:
        res.append(_c("Crea la función con el parámetro del año", 1.5, 1.5, "Recibe el año como parámetro entero."))
    elif m and re.search(r"@\w+", m.group(1)):
        res.append(_c("Crea la función con el parámetro del año", 1.5, 1,
                      "Recibe un parámetro, pero el año es un número: decláralo INT."))
    elif m:
        res.append(_c("Crea la función con el parámetro del año", 1.5, 0.5,
                      "La función no recibe el año: `CREATE FUNCTION nombre (@ANIO INT)`."))
    else:
        res.append(_c("Crea la función con el parámetro del año", 1.5, 0,
                      "No encontré `CREATE FUNCTION nombre (@ANIO INT) RETURNS ...`."))

    tabla = re.search(r"\bRETURNS\s+(?:@\w+\s+)?TABLE\b", t)
    devuelve = re.search(r"\bRETURN\s*\(?\s*SELECT\b", t) or (tabla and re.search(r"\bINSERT\s+(?:INTO\s+)?@\w+", t))
    res.append(_c("Devuelve una tabla", 1.5, (1 if tabla else 0) + (0.5 if tabla and devuelve else 0),
                  "RETURNS TABLE con el SELECT que la llena." if tabla and devuelve else
                  "Tiene RETURNS TABLE, pero falta `RETURN (SELECT ...)` con la consulta." if tabla else
                  "La función debe devolver una tabla: `RETURNS TABLE AS RETURN (SELECT ...)`."))

    cuerpo = t[tabla.end():] if tabla else t
    faltan = [x for x in v["tablas"] if not re.search(rf"\b(?:FROM|JOIN)\s+{x}\b", cuerpo)]
    faltan_on = [k for k in v["uniones"] if not re.search(rf"(?:\w+\.)?{k}\s*=\s*(?:\w+\.)?{k}\b", cuerpo)]
    ganados = 2 * (len(v["tablas"]) - len(faltan)) / len(v["tablas"]) * 0.6 + \
        2 * (len(v["uniones"]) - len(faltan_on)) / len(v["uniones"]) * 0.4
    fallas = []
    if faltan:
        fallas.append(f"falta unir {_lista(faltan)}")
    if faltan_on:
        fallas.append(f"falta relacionar por {_lista(faltan_on)} (`ON A.{faltan_on[0]} = B.{faltan_on[0]}`)")
    res.append(_c("Une las tablas necesarias", 2, ganados,
                  _texto(fallas, f"Une {_lista(v['tablas'])} por sus claves.")))

    sel = re.search(r"\bSELECT\b(.*?)\bFROM\b", cuerpo, re.S)
    lista = sel.group(1) if sel else ""
    faltan_c = [et for et, rx, veces in v["columnas"] if len(re.findall(rx, lista)) < veces]
    n = len(v["columnas"])
    res.append(_c("Presenta las columnas pedidas", 3, 3 * (n - len(faltan_c)) / n,
                  "Presenta todo lo que pide el enunciado." if not faltan_c else
                  f"En el SELECT falta {_lista(faltan_c)}." +
                  (" La edad se calcula con `DATEDIFF(YEAR, C.FECHA_NAC, GETDATE())`." if "la edad" in faltan_c else "")))

    col = v["filtro"]
    if _anio_igual(cuerpo, col, r"@\w+"):
        res.append(_c("Filtra por el año enviado", 2, 2, f"Compara YEAR({col}) con el parámetro."))
    elif _anio_igual(cuerpo, col, r"\d{4}\b"):
        res.append(_c("Filtra por el año enviado", 2, 0.75,
                      f"Comparas YEAR({col}) con un año fijo: hay que compararlo con el parámetro (`= @ANIO`)."))
    elif re.search(rf"\b{col}\s*=\s*@\w+", cuerpo):
        res.append(_c("Filtra por el año enviado", 2, 0.75,
                      f"Comparas la fecha completa con el año: hay que tomar solo el año, `YEAR({col}) = @ANIO`."))
    else:
        res.append(_c("Filtra por el año enviado", 2, 0,
                      f"Falta la condición `WHERE YEAR({col}) = @ANIO`."))
    return res


def _calificar_6(v: dict, crudo: str, t: str) -> list[dict]:
    return _calificar_6_ventas(v, crudo, t) if v["tipo"] == "ventas" else _calificar_6_trigger(v, crudo, t)


def _calificar_6_ventas(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    prod = e["producto"]
    a, b = v["detalles"]
    res = []

    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?PROC(?:EDURE)?\s+[\w.]+(.*?)\bAS\b", t, re.S)
    params = re.findall(r"@\w+", m.group(1)) if m else []
    res.append(_c("Crea el procedimiento con el número de ventas", 1, (0.5 if m else 0) + (0.5 if params else 0),
                  "Recibe el número de ventas como parámetro." if m and params else
                  "Falta el parámetro con el número de ventas: `CREATE PROCEDURE nombre @NUMERO INT`." if m else
                  "No encontré `CREATE PROCEDURE nombre @NUMERO INT AS`."))

    ultima = re.search(r"\bMAX\s*\(\s*(?:\w+\.)?FECHA_REGISTRO\s*\)", t) or \
        re.search(r"\bTOP\s*\(?\s*1\s*\)?[^;]*?FECHA_REGISTRO[^;]*?\bORDER\s+BY\s+(?:\w+\.)?FECHA_REGISTRO\s+DESC", t, re.S)
    res.append(_c("Toma la última fecha de ventas", 1, 1 if ultima else 0,
                  "Toma la última fecha con MAX(FECHA_REGISTRO)." if ultima else
                  "Falta tomar la última fecha: `SELECT @FECHA = MAX(FECHA_REGISTRO) FROM FACTURA`."))

    whiles = re.findall(r"\bWHILE\b([^\n]*)", t)
    con_param = any(re.search(r"@\w+\s*(?:<=|<|>=|>)\s*@\w+|@\w+\s*>\s*0", w) for w in whiles)
    incrementa = bool(re.search(r"\bSET\s+(@\w+)\s*=\s*\1\s*[+-]\s*1\b|\bSET\s+@\w+\s*[+-]=\s*1\b", t))
    res.append(_c("Repite por cada venta con WHILE", 1.5,
                  (0.75 if whiles else 0) + (0.5 if con_param else 0) + (0.25 if incrementa else 0),
                  _texto(([] if whiles else ["falta el ciclo WHILE que genera cada venta"]) +
                         ([] if con_param or not whiles else ["el WHILE debe compararse con el parámetro (`WHILE @I <= @NUMERO`)"]) +
                         ([] if incrementa else ["falta aumentar el contador (`SET @I = @I + 1`)"]),
                         "Repite el ciclo tantas veces como ventas se pidieron.")))

    dateadd = re.search(r"\bDATEADD\s*\(\s*(?:DAY|DD|D)\s*,", t)
    azar = bool(re.search(_AZAR, t))
    res.append(_c("Genera fechas aleatorias", 1, (0.5 if dateadd else 0) + (0.5 if dateadd and azar else 0),
                  "Suma días al azar a la última fecha con DATEADD." if dateadd and azar else
                  "Usas DATEADD, pero los días no son aleatorios (usa RAND() o NEWID())." if dateadd else
                  "Falta generar la fecha: `DATEADD(DAY, ABS(CHECKSUM(NEWID())) % 6, @FECHA)`."))

    cli = re.search(r"\bFROM\s+CLIENTE\b[^;]{0,150}?\bNEWID\b", t, re.S) or \
        re.search(r"@\w*CLIENTE\w*\s*=[^;\n]{0,80}?" + _AZAR, t)
    res.append(_c("Elige el cliente al azar", 0.5, 0.5 if cli else 0,
                  "Toma un cliente al azar." if cli else
                  "Falta el cliente al azar: `SELECT TOP 1 @IDCLIENTE = IDCLIENTE FROM CLIENTE ORDER BY NEWID()`."))

    span = b - a + 1
    rango = any(re.search(p, t) for p in (rf"%\s*\(?\s*{span}\b", rf"\bRAND\s*\(\s*\)\s*\*\s*\(?\s*{span}\b",
                                         rf"\b{span}\s*\*\s*RAND\b", rf"%\s*\(\s*{b}\s*-\s*{a}\s*\+\s*1\s*\)"))
    ganados = (0.75 if len(whiles) >= 2 else 0) + (0.5 if azar else 0) + (0.25 if rango else 0)
    res.append(_c(f"Genera entre {a} y {b} detalles", 1.5, ganados,
                  _texto(([] if len(whiles) >= 2 else ["falta un segundo WHILE, dentro del de ventas, para los detalles"]) +
                         ([] if azar else ["el número de detalles debe salir al azar"]) +
                         ([] if rango else [f"no veo el rango de {a} a {b}: `{a} + ABS(CHECKSUM(NEWID())) % {span}`"]),
                         f"Genera al azar entre {a} y {b} detalles por factura.")))

    sel = re.search(rf"\bSELECT\b[^;]{{0,200}}?\bPRECIO\b[^;]{{0,200}}?\bFROM\s+{prod}\b([^;]{{0,200}}?)\bNEWID\b", t, re.S) or \
        re.search(rf"\bSELECT\b[^;]{{0,200}}?\bFROM\s+{prod}\b([^;]{{0,200}}?)\bNEWID\b", t, re.S)
    precio = bool(re.search(rf"\bPRECIO\b", t))
    fallas, ganados = [], 0.0
    if sel:
        ganados = 1.5 if precio else 1
        if not precio:
            fallas.append(f"también hay que tomar el PRECIO del {e['singular']}")
        if v["activos"] and not re.search(r"\bACTIVO\s*=\s*1\b", sel.group(0)):
            fallas.append("solo se deben tomar los que tengan ACTIVO = 1")
            ganados -= 0.5
    elif re.search(rf"\bFROM\s+{prod}\b", t):
        ganados = 0.5
        fallas.append(f"tomas el {e['singular']}, pero no al azar: `SELECT TOP 1 ... FROM {prod} ORDER BY NEWID()`")
    else:
        fallas.append(f"falta tomar el {e['singular']} y su precio al azar: "
                      f"`SELECT TOP 1 @ID{prod} = ID{prod}, @PRECIO = PRECIO FROM {prod} ORDER BY NEWID()`")
    res.append(_c(f"Toma el {e['singular']} y su precio al azar", 1.5, ganados,
                  _texto(fallas, f"Toma un {e['singular']} al azar con su precio.")))

    ins_f = bool(re.search(r"\bINSERT\s+(?:INTO\s+)?FACTURA\b", t))
    ins_d = bool(re.search(r"\bINSERT\s+(?:INTO\s+)?FACTURADETALLE\b", t))
    fallas = ([] if ins_f else ["falta el INSERT INTO FACTURA"]) + ([] if ins_d else ["falta el INSERT INTO FACTURADETALLE"])
    if v["stock"]:
        stk = bool(re.search(rf"\bUPDATE\s+{prod}\b[^;]*?\bSTOCK\s*=\s*(?:\w+\.)?STOCK\s*-", t, re.S))
        if not stk:
            fallas.append(f"falta descontar el stock: `UPDATE {prod} SET STOCK = STOCK - @CANT WHERE ID{prod} = ...`")
        res.append(_c("Inserta la factura, los detalles y descuenta el stock", 1, 0.35 * ins_f + 0.35 * ins_d + 0.3 * stk,
                      _texto(fallas, "Inserta la cabecera, los detalles y descuenta el stock.")))
    else:
        res.append(_c("Inserta la factura y sus detalles", 1, 0.5 * ins_f + 0.5 * ins_d,
                      _texto(fallas, "Inserta la cabecera y cada detalle.")))

    ups = [s for o, s in ((objetivo(s, "UPDATE", e["tablas"]), s) for s in sentencias(t, "UPDATE", frozenset({"SET"})))
           if o == "FACTURA"]
    total = any(re.search(r"\bTOTAL\s*=", s) for s in ups)
    suma = bool(re.search(r"\bSUM\s*\(\s*(?:\w+\.)?SUBTOTAL\b|\bSUM\s*\([^)]*CANT", t) or
                re.search(r"\bSET\s+(@\w+)\s*=\s*\1\s*\+", t) or re.search(r"\bSET\s+@\w+\s*\+=", t))
    iva = _porcentaje(t, v["iva"])
    res.append(_c("Calcula el total y actualiza la factura", 1, 0.5 * total + 0.25 * suma + 0.25 * iva,
                  _texto(([] if total else ["falta el `UPDATE FACTURA SET SUBTOTAL = ..., IVA = ..., TOTAL = ...`"]) +
                         ([] if suma else ["el subtotal es la suma de los detalles: `SUM(SUBTOTAL)` de FACTURADETALLE"]) +
                         ([] if iva else [f"no veo el IVA del {v['iva']}% ({v['iva'] / 100:.2f})"]),
                         "Calcula subtotal, IVA y total y actualiza la factura.")))
    return res


def _calificar_6_trigger(v: dict, crudo: str, t: str) -> list[dict]:
    e = ESQUEMAS[v["esquema"]]
    prod = e["producto"]
    res = []

    m = re.search(r"\b(?:CREATE|ALTER)\s+(?:OR\s+ALTER\s+)?TRIGGER\s+[\w.]+\s+ON\s+(\w+)\s+(AFTER|FOR|INSTEAD\s+OF)\s+([A-Z ,]+?)\s+AS\b", t)
    if m and m.group(1) == prod and "UPDATE" in m.group(3) and not m.group(2).startswith("INSTEAD"):
        res.append(_c(f"Crea el trigger sobre {prod} al actualizar", 1.5, 1.5, f"Trigger AFTER UPDATE sobre {prod}."))
    elif m and m.group(1) == prod and "UPDATE" in m.group(3):
        res.append(_c(f"Crea el trigger sobre {prod} al actualizar", 1.5, 0.75,
                      "Con INSTEAD OF UPDATE el cambio de precio no se guarda a menos que lo repitas dentro del "
                      "trigger: aquí corresponde AFTER UPDATE."))
    elif m and m.group(1) == prod:
        res.append(_c(f"Crea el trigger sobre {prod} al actualizar", 1.5, 0.75,
                      f"El trigger debe dispararse con UPDATE (`AFTER UPDATE`), no con {m.group(3).strip()}."))
    elif m:
        res.append(_c(f"Crea el trigger sobre {prod} al actualizar", 1.5, 0.5,
                      f"El trigger está sobre {m.group(1)}, pero el precio que cambia está en {prod}."))
    else:
        res.append(_c(f"Crea el trigger sobre {prod} al actualizar", 1.5, 0,
                      f"No encontré `CREATE TRIGGER nombre ON {prod} AFTER UPDATE AS`."))

    precio = re.search(r"\bUPDATE\s*\(\s*PRECIO\s*\)", t) or \
        re.search(r"\w+\.PRECIO\s*(?:<>|!=)\s*\w+\.PRECIO", t)
    res.append(_c("Actúa solo cuando cambia el precio", 1, 1 if precio else 0,
                  "Comprueba que el cambio sea del precio." if precio else
                  "El trigger debe actuar solo si cambió el precio: `IF UPDATE(PRECIO)` o comparando inserted.PRECIO "
                  "con deleted.PRECIO."))

    cursor, consulta = _cursor(t)
    abre = bool(cursor and re.search(rf"\bOPEN\s+{cursor}\b", t))
    fetch = len(re.findall(rf"\bFETCH\s+(?:NEXT\s+)?FROM\s+{cursor}\s+INTO\b", t)) if cursor else 0
    ciclo = bool(re.search(r"\bWHILE\s+@@FETCH_STATUS\s*=\s*0\b", t))
    cierra = bool(cursor and re.search(rf"\bCLOSE\s+{cursor}\b", t) and re.search(rf"\bDEALLOCATE\s+{cursor}\b", t))
    fallas = []
    if not cursor:
        fallas.append("falta `DECLARE nombre CURSOR FOR SELECT ...`")
    if not abre or fetch < 2:
        fallas.append("falta OPEN y un FETCH antes y otro al final del ciclo")
    if not ciclo:
        fallas.append("el ciclo debe ser `WHILE @@FETCH_STATUS = 0`")
    if not cierra:
        fallas.append("al final va CLOSE y DEALLOCATE")
    res.append(_c("Usa un cursor completo", 1.5,
                  0.5 * bool(cursor) + 0.25 * abre + 0.25 * (fetch >= 2) + 0.25 * ciclo + 0.25 * cierra,
                  _texto(fallas, f"Cursor {cursor}: DECLARE, OPEN, FETCH, WHILE, CLOSE y DEALLOCATE.")))

    usa_ins = bool(re.search(r"\bINSERTED\b", consulta))
    usa_fd = bool(re.search(r"\bFACTURADETALLE\b", consulta))
    res.append(_c(f"El cursor recorre los detalles de los {e['plural']} actualizados", 0.5, 0.25 * usa_ins + 0.25 * usa_fd,
                  f"El cursor une FACTURADETALLE con inserted." if usa_ins and usa_fd else
                  f"La consulta del cursor debe tomar los detalles (FACTURADETALLE) de los {e['plural']} que están en "
                  f"la tabla inserted."))

    ups = [(objetivo(s, "UPDATE", e["tablas"]), s) for s in sentencias(t, "UPDATE", frozenset({"SET"}))]
    det = [s for o, s in ups if o == "FACTURADETALLE"]
    fac = [s for o, s in ups if o == "FACTURA"]
    if det:
        s = " ".join(det)
        p_ok = bool(re.search(r"\bSET\b.*?\bPRECIO\s*=", s, re.S))
        s_ok = bool(re.search(r"\bSUBTOTAL\s*=[^,;]*\bCANT\b|\bSUBTOTAL\s*=[^,;]*@\w+\s*\*\s*@\w+", s, re.S))
        w_ok = bool(re.search(r"\bWHERE\b.*@\w+", s, re.S))
        res.append(_c("Actualiza precio y subtotal en FACTURADETALLE", 1.5, 0.5 * p_ok + 0.75 * s_ok + 0.25 * w_ok,
                      _texto(([] if p_ok else ["falta cambiar el PRECIO del detalle"]) +
                             ([] if s_ok else ["el SUBTOTAL del detalle es CANT * PRECIO nuevo"]) +
                             ([] if w_ok else ["el UPDATE debe filtrar con la variable del cursor"]),
                             "Actualiza el detalle con el precio nuevo y su subtotal.")))
    else:
        res.append(_c("Actualiza precio y subtotal en FACTURADETALLE", 1.5, 0,
                      "Falta `UPDATE FACTURADETALLE SET PRECIO = @PRECIO, SUBTOTAL = CANT * @PRECIO WHERE ...`."))

    if fac:
        s = " ".join(fac)
        sub = bool(re.search(r"\bSUBTOTAL\s*=\s*\(?\s*(?:SELECT\s+)?SUM\s*\(", s) or re.search(r"\bSUM\s*\(", t))
        tot = bool(re.search(r"\bTOTAL\s*=", s))
        iva = bool(re.search(r"\bIVA\s*=", s))
        res.append(_c("Recalcula los totales de FACTURA", 1.5, 0.75 * sub + 0.5 * tot + 0.25 * iva,
                      _texto(([] if sub else ["el subtotal de la factura es la SUM(SUBTOTAL) de sus detalles"]) +
                             ([] if iva else [f"falta recalcular el IVA ({v['iva']}%)"]) +
                             ([] if tot else ["falta recalcular el TOTAL"]),
                             "Recalcula subtotal, IVA y total de la factura.")))
    else:
        res.append(_c("Recalcula los totales de FACTURA", 1.5, 0,
                      "Falta `UPDATE FACTURA SET SUBTOTAL = (SELECT SUM(SUBTOTAL) ...), IVA = ..., TOTAL = ...`."))

    edad = re.search(_EDAD, t) or re.search(r"\bFECHA_NAC\s*<=?\s*DATEADD\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*-", t)
    num = re.search(rf"(?:>\s*{v['edad']}|>=\s*{v['edad'] + 1})(?!\d)", t) or \
        re.search(rf"DATEADD\s*\(\s*(?:YEAR|YY|YYYY)\s*,\s*-\s*{v['edad']}\b", t)
    actual = _anio_igual(t, "FECHA_REGISTRO", _AHORA)
    previo = bool(re.search(r"\bISNULL\s*\(\s*(?:\w+\.)?DSCTO\s*,\s*0\s*\)\s*=\s*0|\b(?:\w+\.)?DSCTO\s*=\s*0\b|"
                            r"\b(?:\w+\.)?DSCTO\s+IS\s+NULL\b", t))
    pct = _porcentaje(t, v["pct"]) and bool(re.search(r"\bDSCTO\s*=", t))
    fallas = []
    if not (edad and num):
        fallas.append(f"falta la edad del cliente mayor a {v['edad']}: `DATEDIFF(YEAR, C.FECHA_NAC, GETDATE()) > {v['edad']}`")
    if not actual:
        fallas.append("solo las facturas del año actual: `YEAR(F.FECHA_REGISTRO) = YEAR(GETDATE())`")
    if not previo:
        fallas.append("solo si no tiene descuento previo: `ISNULL(F.DSCTO, 0) = 0`")
    if not pct:
        fallas.append(f"el descuento es del {v['pct']}%: `SET DSCTO = SUBTOTAL * {v['pct'] / 100:.2f}`")
    res.append(_c(f"Descuento del {v['pct']}% a mayores de {v['edad']} años", 1.5,
                  0.25 * bool(edad) + 0.25 * bool(num) + 0.4 * actual + 0.3 * previo + 0.3 * pct,
                  _texto(fallas, "Aplica el descuento solo cuando corresponde.")))

    tc = [bool(re.search(x, t)) for x in (r"\bBEGIN\s+TRY\b", r"\bEND\s+TRY\b", r"\bBEGIN\s+CATCH\b", r"\bEND\s+CATCH\b")]
    catch = re.search(r"\bBEGIN\s+CATCH\b(.*?)(?:\bEND\s+CATCH\b|$)", t, re.S)
    informa = bool(catch and re.search(r"\b(ERROR_MESSAGE|THROW|RAISERROR|ROLLBACK|PRINT|SELECT)\b", catch.group(1)))
    res.append(_c("Captura errores con TRY…CATCH", 1, (0.75 if all(tc) else 0.35 if any(tc) else 0) + 0.25 * informa,
                  "BEGIN TRY … END TRY BEGIN CATCH … END CATCH, e informa el error." if all(tc) and informa else
                  "En el CATCH informa el error (ERROR_MESSAGE, THROW o RAISERROR)." if all(tc) else
                  "Faltan los bloques BEGIN TRY, END TRY, BEGIN CATCH y END CATCH."))
    return res


_CALIFICADORES = {1: _calificar_1, 2: _calificar_2, 3: _calificar_3, 4: _calificar_4, 5: _calificar_5, 6: _calificar_6}


def calificar(numero: int, v: dict, codigo: str) -> tuple[list[dict], float, float]:
    """Devuelve (criterios, puntaje, máximo). El máximo siempre es 10."""
    crudo = limpiar(codigo)
    t = sin_cadenas(crudo)
    if len(re.findall(r"[A-Z]{2,}", t)) < 3:
        return ([_c("Respuesta", 10, 0, "No escribiste código para calificar.")], 0.0, 10.0)
    criterios = _CALIFICADORES[numero](v, crudo, t)
    maximo = round(sum(c["puntos"] for c in criterios), 2)
    puntaje = round(min(maximo, sum(c["ganados"] for c in criterios)), 2)
    return criterios, puntaje, maximo
