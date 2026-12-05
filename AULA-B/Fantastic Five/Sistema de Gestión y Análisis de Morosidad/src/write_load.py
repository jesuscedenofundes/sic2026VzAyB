import json
import os
import shutil
from typing import Any

from src.config.parametros import ConfiguracionGlobal
from src.models import Cartera
from src.models.excepciones import ErrorEnLeerJSON

# Ruta base del archivo JSON de persistencia ubicado en la carpeta `data/` del proyecto.
DIRECTORIO = os.path.dirname(os.path.abspath(__file__))
RUTA_JSON = os.path.join(DIRECTORIO, "..", "data", "base_dato.json")


def crear_respaldo_bak() -> bool:
    """Crea un respaldo `.bak` solo si `RUTA_JSON` existe y contiene JSON válido."""
    if not os.path.exists(RUTA_JSON) or os.path.getsize(RUTA_JSON) == 0:
        return False
    try:
        with open(RUTA_JSON, "r", encoding="utf-8") as r:
            json.load(r)
        ruta_bak = f"{RUTA_JSON}.bak"
        shutil.copy2(RUTA_JSON, ruta_bak)
        return True
    except (OSError, json.JSONDecodeError):
        return False


def restaurar_desde_bak() -> bool:
    """Restaura `RUTA_JSON` desde `.bak` de forma atómica si el respaldo es íntegro."""
    ruta_bak = f"{RUTA_JSON}.bak"
    if not os.path.exists(ruta_bak) or os.path.getsize(ruta_bak) == 0:
        return False

    ruta_temp = f"{RUTA_JSON}.tmp"
    try:
        # Se valida estructura mínima antes de restaurar para no propagar un .bak dañado.
        with open(ruta_bak, "r", encoding="utf-8") as r:
            datos_bak = json.load(r)
        if not isinstance(datos_bak, dict) or "clientes" not in datos_bak:
            return False

        contenido = json.dumps(datos_bak, indent=4, ensure_ascii=False)
        if not contenido.strip():
            return False

        # Reemplazo atómico equivalente al guardado principal para evitar cortes a medias.
        with open(ruta_temp, "w", encoding="utf-8") as w:
            w.write(contenido)
            w.flush()
            os.fsync(w.fileno())

        os.replace(ruta_temp, RUTA_JSON)
        return True
    except (OSError, json.JSONDecodeError, TypeError):
        try:
            if os.path.exists(ruta_temp):
                os.remove(ruta_temp)
        except OSError:
            pass
        return False


def iniciar_tasa() -> tuple[float | None, str | None]:
    """Obtiene la tasa BCV y su fecha de vigencia `(tasa, fecha)` o `(None, None)`."""
    from src.bcv import obtener_tasa_bcv

    try:
        resultado = obtener_tasa_bcv()
        if resultado is not None and len(resultado) >= 2:
            return resultado[0], resultado[1]
        return None, None
    except Exception:
        return None, None


def iniciar_config(tasa: float | None = None, fecha: str | None = None):
    """Inicializa `ConfiguracionGlobal` con la tasa y fecha dadas o desde BCV."""
    if tasa is None and fecha is None:
        tasa, fecha = iniciar_tasa()
        if tasa is None:
            return False

    if isinstance(tasa, bool) or not isinstance(tasa, (int, float)):
        raise TypeError("La tasa BCV debe ser un número real positivo.")
    if tasa <= 0:
        raise ValueError("La tasa BCV debe ser estrictamente mayor que cero.")

    fecha_limpia = (
        fecha.strip() if isinstance(fecha, str) and fecha.strip() else None
    )
    return ConfiguracionGlobal(
        tasa_bcv=float(tasa),
        fecha_actualizacion=fecha_limpia,
    )


def verificar_ruta(ruta: str | None = None) -> bool:
    """Asegura que el directorio destino del archivo JSON exista antes de leer o escribir."""
    ruta_objetivo = ruta if ruta is not None else RUTA_JSON
    try:
        carpeta = os.path.dirname(ruta_objetivo)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        return True
    except OSError:
        return False


def escribir_datos(cartera: Cartera) -> bool:
    """Serializa `Cartera` de forma atómica (`.tmp` + `fsync` + `os.replace`) creando respaldo `.bak`."""
    if not isinstance(cartera, Cartera):
        return False
    if not verificar_ruta(RUTA_JSON):
        return False

    ruta_temp = f"{RUTA_JSON}.tmp"
    try:
        datos_dict = cartera.to_dict()
        if not datos_dict:
            return False

        contenido = json.dumps(datos_dict, indent=4, ensure_ascii=False)
        if not contenido.strip():
            return False

        crear_respaldo_bak()

        with open(ruta_temp, "w", encoding="utf-8") as w:
            w.write(contenido)
            w.flush()
            os.fsync(w.fileno())

        os.replace(ruta_temp, RUTA_JSON)
        return True
    except (OSError, TypeError, AttributeError):
        try:
            if os.path.exists(ruta_temp):
                os.remove(ruta_temp)
        except OSError:
            pass
        return False


def resolver_config_base(
    tasa_actual: float | None,
    fecha_actual: str | None = None,
) -> ConfiguracionGlobal:
    """Construye una `ConfiguracionGlobal` base válida o lanza `ErrorEnLeerJSON`."""
    if (
        isinstance(tasa_actual, (int, float))
        and not isinstance(tasa_actual, bool)
        and tasa_actual > 0
    ):
        fecha_limpia = (
            fecha_actual.strip()
            if isinstance(fecha_actual, str) and fecha_actual.strip()
            else None
        )
        return ConfiguracionGlobal(
            tasa_bcv=float(tasa_actual),
            fecha_actualizacion=fecha_limpia,
        )

    config = iniciar_config()
    if not config or isinstance(config, bool):
        raise ErrorEnLeerJSON("No se pudo inicializar ConfiguracionGlobal.")
    return config


def _cargar_diccionario_json(ruta: str) -> dict[str, Any]:
    """Abre y parsea el JSON validando que su raíz sea un diccionario."""
    try:
        with open(ruta, "r", encoding="utf-8") as r:
            datos = json.load(r)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as e:
        raise ErrorEnLeerJSON(f"Error al leer el archivo JSON: {e}") from e

    if not isinstance(datos, dict):
        raise ErrorEnLeerJSON("Estructura inválida en el archivo JSON.")
    return datos


def _reconstruir_cartera_desde_json(
    ruta: str,
    tasa_actual: float | None,
    fecha_actual: str | None,
) -> Cartera:
    """Reconstruye `ConfiguracionGlobal` y `Cartera` desde un archivo JSON en disco."""
    d = _cargar_diccionario_json(ruta)

    if "configuracion" in d and isinstance(d["configuracion"], dict):
        config = ConfiguracionGlobal.from_dict(d["configuracion"])
        if (
            isinstance(tasa_actual, (int, float))
            and not isinstance(tasa_actual, bool)
            and tasa_actual > 0
        ):
            fecha_limpia = (
                fecha_actual.strip()
                if isinstance(fecha_actual, str) and fecha_actual.strip()
                else None
            )
            config.actualizar_tasa_bcv(float(tasa_actual), fecha=fecha_limpia)
    else:
        config = resolver_config_base(tasa_actual, fecha_actual)

    try:
        return Cartera.from_dict(d, configuracion=config)
    except (KeyError, TypeError, ValueError) as e:
        raise ErrorEnLeerJSON(f"Error al reconstruir Cartera: {e}") from e


def leer_datos(
    sincronizar_bcv: bool = True,
    recuperar_bak: bool = True,
) -> Cartera:
    """Carga `data/base_dato.json` y reconstruye `Cartera`, con recuperación automática desde `.bak`."""
    if sincronizar_bcv:
        tasa_actual, fecha_actual = iniciar_tasa()
    else:
        tasa_actual, fecha_actual = None, None

    if not verificar_ruta(RUTA_JSON) or not os.path.exists(RUTA_JSON):
        # Si falta el principal pero existe un respaldo íntegro, se intenta recuperar antes de crear uno vacío.
        if recuperar_bak and restaurar_desde_bak():
            return _reconstruir_cartera_desde_json(RUTA_JSON, tasa_actual, fecha_actual)
        config = resolver_config_base(tasa_actual, fecha_actual)
        return Cartera(config)

    try:
        return _reconstruir_cartera_desde_json(RUTA_JSON, tasa_actual, fecha_actual)
    except ErrorEnLeerJSON as exc:
        # Ante JSON corrupto, intenta restaurar desde `.bak` antes de abortar para no perder datos.
        if recuperar_bak and restaurar_desde_bak():
            return _reconstruir_cartera_desde_json(RUTA_JSON, tasa_actual, fecha_actual)
        raise ErrorEnLeerJSON(
            f"{exc} No se pudo recuperar un respaldo .bak válido."
        ) from exc
