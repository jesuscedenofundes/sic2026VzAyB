import sqlite3

RUTA_BD = "aldia.db"


class _ConexionAutoCierre(sqlite3.Connection):
    """Conexion SQLite que confirma/revierte y cierra automaticamente en `with`."""

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            return super().__exit__(exc_type, exc_val, exc_tb)
        finally:
            self.close()


def conectar():
    conn = sqlite3.connect(RUTA_BD, factory=_ConexionAutoCierre)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _asegurar_columna(cursor, tabla, columna, definicion):
    """Agrega una columna de forma segura si todavia no existe en SQLite."""
    cursor.execute(f"PRAGMA table_info({tabla})")
    columnas_existentes = {fila["name"] for fila in cursor.fetchall()}
    if columna not in columnas_existentes:
        cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def inicializar_bd():
    with conectar() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS facturas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                remitente TEXT NOT NULL,
                concepto TEXT NOT NULL,
                categoria TEXT NOT NULL,
                monto_total REAL NOT NULL,
                saldo_pendiente REAL NOT NULL,
                recargo_mora REAL DEFAULT 0.0,
                fecha_emision TEXT NOT NULL,
                fecha_limite TEXT NOT NULL,
                modalidad TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente',
                moneda TEXT NOT NULL DEFAULT 'BS',
                monto_original REAL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cuotas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factura_id INTEGER NOT NULL,
                numero_cuota INTEGER NOT NULL,
                monto_cuota REAL NOT NULL,
                fecha_vencimiento TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'pendiente',
                FOREIGN KEY (factura_id) REFERENCES facturas(id) ON DELETE CASCADE
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pagos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factura_id INTEGER NOT NULL,
                cuota_id INTEGER,
                monto_abonado REAL NOT NULL,
                fecha_pago TEXT NOT NULL,
                evito_mora INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (factura_id) REFERENCES facturas(id) ON DELETE CASCADE,
                FOREIGN KEY (cuota_id) REFERENCES cuotas(id) ON DELETE SET NULL
            )
        """)

        # --- tablas complementarias del perfil financiero ---

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS configuracion_usuario (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS perfil_salud (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                condicion TEXT NOT NULL,
                tipo TEXT NOT NULL DEFAULT 'cronica',
                descripcion TEXT NOT NULL DEFAULT '',
                monto_mensual REAL NOT NULL DEFAULT 0.0,
                frecuencia_dias INTEGER NOT NULL DEFAULT 30,
                activa INTEGER NOT NULL DEFAULT 1,
                moneda TEXT NOT NULL DEFAULT 'BS'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS servicios_fijos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL DEFAULT 'servicios',
                monto_estimado REAL NOT NULL,
                dia_vencimiento INTEGER NOT NULL,
                recargo_mora REAL NOT NULL DEFAULT 0.0,
                activo INTEGER NOT NULL DEFAULT 1,
                moneda TEXT NOT NULL DEFAULT 'BS'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS gastos_ocio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                concepto TEXT NOT NULL,
                monto REAL NOT NULL,
                fecha TEXT NOT NULL,
                moneda TEXT NOT NULL DEFAULT 'BS'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ingresos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fuente TEXT NOT NULL,
                tipo TEXT NOT NULL,
                monto REAL NOT NULL,
                frecuencia_dias INTEGER,
                dia_cobro INTEGER,
                fecha TEXT NOT NULL,
                activo INTEGER NOT NULL DEFAULT 1,
                moneda TEXT NOT NULL DEFAULT 'BS'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tasas_cambio (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tasa_bs_por_usd REAL NOT NULL,
                fuente TEXT NOT NULL DEFAULT 'manual',
                fecha TEXT NOT NULL
            )
        """)

        # Migracion segura para bases de datos existentes sin columnas de moneda
        _asegurar_columna(cursor, "facturas", "moneda", "TEXT NOT NULL DEFAULT 'BS'")
        _asegurar_columna(cursor, "facturas", "monto_original", "REAL")
        _asegurar_columna(cursor, "perfil_salud", "moneda", "TEXT NOT NULL DEFAULT 'BS'")
        _asegurar_columna(cursor, "servicios_fijos", "moneda", "TEXT NOT NULL DEFAULT 'BS'")
        _asegurar_columna(cursor, "gastos_ocio", "moneda", "TEXT NOT NULL DEFAULT 'BS'")
        _asegurar_columna(cursor, "ingresos", "moneda", "TEXT NOT NULL DEFAULT 'BS'")

        conn.commit()


# --- funciones puente para facturas ---

def agregar_factura(remitente, concepto, categoria, monto_total, recargo_mora,
                    fecha_emision, fecha_limite, modalidad="pago_unico",
                    moneda="BS", monto_original=None):
    monto_orig = round(float(monto_total if monto_original is None else monto_original), 2)
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO facturas (
                remitente, concepto, categoria, monto_total, saldo_pendiente,
                recargo_mora, fecha_emision, fecha_limite, modalidad, estado,
                moneda, monto_original
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pendiente', ?, ?)
        """, (
            remitente, concepto, categoria, monto_total, monto_total,
            recargo_mora, fecha_emision, fecha_limite, modalidad,
            moneda, monto_orig
        ))
        conn.commit()
        return cursor.lastrowid


def obtener_facturas(estado=None):
    with conectar() as conn:
        cursor = conn.cursor()
        if estado:
            cursor.execute("SELECT * FROM facturas WHERE estado = ?", (estado,))
        else:
            cursor.execute("SELECT * FROM facturas")
        return [dict(fila) for fila in cursor.fetchall()]


# --- funciones puente para cuotas ---

def agregar_cuota(factura_id, numero_cuota, monto_cuota, fecha_vencimiento):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO cuotas (
                factura_id, numero_cuota, monto_cuota, fecha_vencimiento, estado
            ) VALUES (?, ?, ?, ?, 'pendiente')
        """, (factura_id, numero_cuota, monto_cuota, fecha_vencimiento))
        conn.commit()
        return cursor.lastrowid


def obtener_cuotas(factura_id=None, estado=None):
    with conectar() as conn:
        cursor = conn.cursor()
        consulta = "SELECT * FROM cuotas WHERE 1=1"
        parametros = []

        if factura_id is not None:
            consulta += " AND factura_id = ?"
            parametros.append(factura_id)
        if estado is not None:
            consulta += " AND estado = ?"
            parametros.append(estado)

        cursor.execute(consulta, parametros)
        return [dict(fila) for fila in cursor.fetchall()]


# --- funciones puente para pagos ---

def registrar_pago(factura_id, monto_abonado, fecha_pago, evito_mora=False, cuota_id=None):
    with conectar() as conn:
        cursor = conn.cursor()

        # 1. guardar el pago en el historial
        cursor.execute("""
            INSERT INTO pagos (
                factura_id, cuota_id, monto_abonado, fecha_pago, evito_mora
            ) VALUES (?, ?, ?, ?, ?)
        """, (factura_id, cuota_id, monto_abonado, fecha_pago, int(evito_mora)))
        pago_id = cursor.lastrowid

        # 2. descontar del saldo pendiente de la factura
        cursor.execute(
            "SELECT saldo_pendiente FROM facturas WHERE id = ?",
            (factura_id,)
        )
        fila = cursor.fetchone()
        if fila:
            nuevo_saldo = max(0.0, round(fila["saldo_pendiente"] - monto_abonado, 2))
            nuevo_estado = "pagada" if nuevo_saldo == 0 else "pendiente"
            cursor.execute("""
                UPDATE facturas
                SET saldo_pendiente = ?, estado = ?
                WHERE id = ?
            """, (nuevo_saldo, nuevo_estado, factura_id))

        # 3. si el pago corresponde a una cuota, marcarla pagada
        if cuota_id is not None:
            cursor.execute(
                "UPDATE cuotas SET estado = 'pagada' WHERE id = ?",
                (cuota_id,)
            )

        conn.commit()
        return pago_id


def obtener_pagos():
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM pagos ORDER BY id ASC")
        return [dict(fila) for fila in cursor.fetchall()]


# --- funciones puente extendidas para facturas, cuotas y pagos ---

def obtener_factura_por_id(factura_id):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM facturas WHERE id = ?", (factura_id,))
        fila = cursor.fetchone()
        return dict(fila) if fila else None


def actualizar_factura(factura_id, remitente, concepto, categoria, monto_total,
                       saldo_pendiente, recargo_mora, fecha_emision,
                       fecha_limite, modalidad, estado, moneda="BS",
                       monto_original=None):
    monto_orig = round(float(monto_total if monto_original is None else monto_original), 2)
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE facturas
            SET remitente = ?, concepto = ?, categoria = ?, monto_total = ?,
                saldo_pendiente = ?, recargo_mora = ?, fecha_emision = ?,
                fecha_limite = ?, modalidad = ?, estado = ?,
                moneda = ?, monto_original = ?
            WHERE id = ?
        """, (
            remitente, concepto, categoria, round(float(monto_total), 2),
            round(float(saldo_pendiente), 2), round(float(recargo_mora), 2),
            fecha_emision, fecha_limite, modalidad, estado,
            moneda, monto_orig, factura_id
        ))
        conn.commit()
        return cursor.rowcount > 0


def eliminar_factura(factura_id):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM facturas WHERE id = ?", (factura_id,))
        conn.commit()
        return cursor.rowcount > 0


def limpiar_datos_bd():
    """Vacia todas las tablas manteniendo el esquema (usado al restaurar respaldo JSON)."""
    with conectar() as conn:
        cursor = conn.cursor()
        for tabla in (
            "pagos",
            "cuotas",
            "facturas",
            "gastos_ocio",
            "ingresos",
            "servicios_fijos",
            "perfil_salud",
            "tasas_cambio",
            "configuracion_usuario",
        ):
            cursor.execute(f"DELETE FROM {tabla}")
        conn.commit()


def actualizar_modalidad_factura(factura_id, modalidad):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE facturas SET modalidad = ? WHERE id = ?",
            (modalidad, factura_id)
        )
        conn.commit()
        return cursor.rowcount > 0


def actualizar_factura_saldo_estado(factura_id, saldo_pendiente, estado):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE facturas
            SET saldo_pendiente = ?, estado = ?
            WHERE id = ?
        """, (round(float(saldo_pendiente), 2), estado, factura_id))
        conn.commit()
        return cursor.rowcount > 0


def reemplazar_cuotas_factura(factura_id, cuotas):
    """Reemplaza las cuotas de una factura y devuelve las filas insertadas."""
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cuotas WHERE factura_id = ?", (factura_id,))
        insertadas = []
        for cuota in cuotas:
            fecha_venc = cuota.get("fecha_vencimiento") or cuota.get("fecha_cuota")
            if "estado" in cuota:
                estado_cuota = cuota["estado"]
            else:
                estado_cuota = "pagada" if cuota.get("pagada") else "pendiente"
            cursor.execute("""
                INSERT INTO cuotas (
                    factura_id, numero_cuota, monto_cuota, fecha_vencimiento, estado
                ) VALUES (?, ?, ?, ?, ?)
            """, (
                factura_id,
                int(cuota["numero_cuota"]),
                round(float(cuota["monto_cuota"]), 2),
                fecha_venc,
                estado_cuota,
            ))
            insertadas.append({
                "id": cursor.lastrowid,
                "factura_id": factura_id,
                "numero_cuota": int(cuota["numero_cuota"]),
                "monto_cuota": round(float(cuota["monto_cuota"]), 2),
                "fecha_vencimiento": fecha_venc,
                "estado": estado_cuota,
            })
        conn.commit()
        return insertadas


def actualizar_estado_cuota(cuota_id, estado):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE cuotas SET estado = ? WHERE id = ?",
            (estado, cuota_id)
        )
        conn.commit()
        return cursor.rowcount > 0


def actualizar_estado_cuota_por_numero(factura_id, numero_cuota, estado):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE cuotas
            SET estado = ?
            WHERE factura_id = ? AND numero_cuota = ?
        """, (estado, factura_id, int(numero_cuota)))
        conn.commit()
        return cursor.rowcount > 0


def insertar_pago_directo(factura_id, monto_abonado, fecha_pago, evito_mora=False, cuota_id=None):
    """Inserta solo el registro en pagos sin alterar el saldo (para logica avanzada)."""
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO pagos (
                factura_id, cuota_id, monto_abonado, fecha_pago, evito_mora
            ) VALUES (?, ?, ?, ?, ?)
        """, (factura_id, cuota_id, round(float(monto_abonado), 2), fecha_pago, int(bool(evito_mora))))
        pago_id = cursor.lastrowid
        conn.commit()
        return pago_id


def eliminar_pago(pago_id):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM pagos WHERE id = ?", (pago_id,))
        conn.commit()
        return cursor.rowcount > 0


def obtener_pagos_detallados():
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.factura_id, p.cuota_id, p.monto_abonado,
                   p.fecha_pago, p.evito_mora, f.remitente, f.categoria
            FROM pagos p
            JOIN facturas f ON p.factura_id = f.id
            ORDER BY p.id ASC
        """)
        return [dict(fila) for fila in cursor.fetchall()]


# --- funciones puente para perfil financiero diferencial ---

def guardar_configuracion(clave, valor):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO configuracion_usuario (clave, valor)
            VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
        """, (str(clave), str(valor)))
        conn.commit()


def obtener_configuracion(clave, default=None):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT valor FROM configuracion_usuario WHERE clave = ?",
            (str(clave),)
        )
        fila = cursor.fetchone()
        return fila["valor"] if fila else default


def obtener_toda_configuracion():
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT clave, valor FROM configuracion_usuario")
        return {fila["clave"]: fila["valor"] for fila in cursor.fetchall()}


def registrar_tasa_cambio(tasa_bs_por_usd, fuente="manual", fecha=""):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tasas_cambio (tasa_bs_por_usd, fuente, fecha)
            VALUES (?, ?, ?)
        """, (round(float(tasa_bs_por_usd), 4), str(fuente), str(fecha)))
        conn.commit()
        return cursor.lastrowid


def obtener_tasas_cambio():
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tasas_cambio ORDER BY id ASC")
        return [dict(fila) for fila in cursor.fetchall()]


def agregar_condicion_salud(condicion, tipo="cronica", descripcion="",
                            monto_mensual=0.0, frecuencia_dias=30, activa=True,
                            moneda="BS"):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO perfil_salud (
                condicion, tipo, descripcion, monto_mensual, frecuencia_dias, activa, moneda
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            condicion, tipo, descripcion,
            round(float(monto_mensual), 2), int(frecuencia_dias), int(bool(activa)),
            moneda
        ))
        conn.commit()
        return cursor.lastrowid


def obtener_condiciones_salud(solo_activas=True):
    with conectar() as conn:
        cursor = conn.cursor()
        if solo_activas:
            cursor.execute("SELECT * FROM perfil_salud WHERE activa = 1 ORDER BY id ASC")
        else:
            cursor.execute("SELECT * FROM perfil_salud ORDER BY id ASC")
        return [dict(fila) for fila in cursor.fetchall()]


def actualizar_estado_condicion_salud(condicion_id, activa):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE perfil_salud SET activa = ? WHERE id = ?",
            (int(bool(activa)), condicion_id)
        )
        conn.commit()
        return cursor.rowcount > 0


def agregar_servicio_fijo(nombre, monto_estimado, dia_vencimiento,
                          categoria="servicios", recargo_mora=0.0, activo=True,
                          moneda="BS"):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO servicios_fijos (
                nombre, categoria, monto_estimado, dia_vencimiento, recargo_mora, activo, moneda
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            nombre, categoria, round(float(monto_estimado), 2),
            int(dia_vencimiento), round(float(recargo_mora), 2), int(bool(activo)),
            moneda
        ))
        conn.commit()
        return cursor.lastrowid


def obtener_servicios_fijos(solo_activos=True):
    with conectar() as conn:
        cursor = conn.cursor()
        if solo_activos:
            cursor.execute("SELECT * FROM servicios_fijos WHERE activo = 1 ORDER BY dia_vencimiento ASC, id ASC")
        else:
            cursor.execute("SELECT * FROM servicios_fijos ORDER BY dia_vencimiento ASC, id ASC")
        return [dict(fila) for fila in cursor.fetchall()]


def actualizar_estado_servicio_fijo(servicio_id, activo):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE servicios_fijos SET activo = ? WHERE id = ?",
            (int(bool(activo)), servicio_id)
        )
        conn.commit()
        return cursor.rowcount > 0


def registrar_gasto_ocio(concepto, monto, fecha, moneda="BS"):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO gastos_ocio (concepto, monto, fecha, moneda)
            VALUES (?, ?, ?, ?)
        """, (concepto, round(float(monto), 2), fecha, moneda))
        conn.commit()
        return cursor.lastrowid


def obtener_gastos_ocio(prefijo_mes=None):
    with conectar() as conn:
        cursor = conn.cursor()
        if prefijo_mes:
            cursor.execute(
                "SELECT * FROM gastos_ocio WHERE fecha LIKE ? ORDER BY fecha ASC, id ASC",
                (f"{prefijo_mes}%",)
            )
        else:
            cursor.execute("SELECT * FROM gastos_ocio ORDER BY fecha ASC, id ASC")
        return [dict(fila) for fila in cursor.fetchall()]


def registrar_ingreso(fuente, tipo, monto, fecha, frecuencia_dias=None,
                      dia_cobro=None, activo=True, moneda="BS"):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO ingresos (
                fuente, tipo, monto, frecuencia_dias, dia_cobro, fecha, activo, moneda
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            fuente, tipo, round(float(monto), 2),
            int(frecuencia_dias) if frecuencia_dias is not None else None,
            int(dia_cobro) if dia_cobro is not None else None,
            fecha, int(bool(activo)), moneda
        ))
        conn.commit()
        return cursor.lastrowid


def obtener_ingresos(tipo=None, solo_activos=True):
    with conectar() as conn:
        cursor = conn.cursor()
        consulta = "SELECT * FROM ingresos WHERE 1=1"
        parametros = []
        if tipo is not None:
            consulta += " AND tipo = ?"
            parametros.append(tipo)
        if solo_activos:
            consulta += " AND activo = 1"
        consulta += " ORDER BY id ASC"
        cursor.execute(consulta, parametros)
        return [dict(fila) for fila in cursor.fetchall()]


def actualizar_estado_ingreso(ingreso_id, activo):
    with conectar() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE ingresos SET activo = ? WHERE id = ?",
            (int(bool(activo)), ingreso_id)
        )
        conn.commit()
        return cursor.rowcount > 0


if __name__ == "__main__":
    inicializar_bd()
    print("base de datos aldia.db lista con todas las tablas de AlDia")