import pandas as pd

df_original = pd.read_csv("./data/data.csv")

columnas_utiles = [
    "user_id",  # Identificador único de cada usuario;
    "subscription_type",  # Tipo de plan
    "monthly_fee",  # Costo mensual del plan
    "avg_watch_time_minutes",  # Minutos vistos al día
    "devices_used",  # Cantidad de dispositivos usados
    "days_since_last_login",  # Días sin entrar a la plataforma
    "churned",  # Indica si el usuario canceló (Yes/No)
]


PRECIOS_PLANES = {"Basic": 7.99, "Standard": 12.99, "Premium": 15.99}
MAX_PANTALLAS_PLAN = {"Basic": 1, "Standard": 2, "Premium": 4}
ORDEN_PLANES = ["Basic", "Standard", "Premium"]


def limpiar_datos(df):
    df = df.copy()
    df.columns = [
        "id_usuario",
        "plan",
        "costo_mensual",
        "minutos_dia",
        "dispositivos",
        "dias_sin_entrar",
        "cancelo",
    ]

    df["costo_mensual"] = df["plan"].map(PRECIOS_PLANES)
    return df

def calcular_metricas(df):
    df = df.copy()
    df["horas_dia"] = round(df["minutos_dia"] / 60, 2)
    df["horas_mes"] = round(df["horas_dia"] * 30, 2)
    df["costo_por_hora"] = round(df["costo_mensual"] / df["horas_mes"], 2)
    precio_plan_inferior = {
        "Basic": 7.99,
        "Standard": 7.99,
        "Premium": 12.99,
    }
    costo_inferior = df["plan"].map(precio_plan_inferior)

    df["ahorro_mes_un_nivel"] = round(df["costo_mensual"] - costo_inferior, 2)
    df["ahorro_anio_un_nivel"] = round(df["ahorro_mes_un_nivel"] * 12, 2)
    
    df["ahorro_mes_si_basic"] = round(df["costo_mensual"] - 7.99, 2)
    df["ahorro_anio_si_basic"] = round(df["ahorro_mes_si_basic"] * 12, 2)

    return df

def _texto_pantallas(cantidad):
    if cantidad == 1:
        return "1 pantalla simultánea"
    return f"{cantidad} pantallas simultáneas"


def plan_minimo_por_pantallas(pantallas):
    if pantallas <= MAX_PANTALLAS_PLAN["Basic"]:
        return "Basic"
    if pantallas <= MAX_PANTALLAS_PLAN["Standard"]:
        return "Standard"
    return "Premium"


def evaluar_plan(df, plan, horas_semana, pantallas):
    if plan not in PRECIOS_PLANES:
        raise ValueError(f"Plan no válido: {plan}")
    if horas_semana < 0:
        raise ValueError("Las horas por semana no pueden ser negativas.")
    if not (1 <= pantallas <= 4):
        raise ValueError("La cantidad de pantallas simultáneas debe estar entre 1 y 4.")

    costo_mensual = PRECIOS_PLANES[plan]
    horas_mes = round(horas_semana * (30 / 7), 2)
    mediana_dataset = round(
        float(df.loc[df["plan"] == plan, "costo_por_hora"].median()), 2
    )
    plan_minimo = plan_minimo_por_pantallas(pantallas)

    idx_actual = ORDEN_PLANES.index(plan)
    idx_minimo = ORDEN_PLANES.index(plan_minimo)

    if horas_mes == 0:
        return {
            "plan_actual": plan,
            "plan_recomendado": "Pausar o cancelar",
            "es_plan_correcto": False,
            "horas_mes": 0.0,
            "costo_mensual": costo_mensual,
            "costo_por_hora": None,
            "mediana_dataset": mediana_dataset,
            "ahorro_mes": costo_mensual,
            "ahorro_anio": round(costo_mensual * 12, 2),
            "motivo": "Con 0 horas a la semana estás pagando por algo que no usas. Te conviene pausar o cancelar la cuenta.",
        }

    costo_por_hora = round(costo_mensual / horas_mes, 2)
    paga_mas_que_mediana = costo_por_hora > mediana_dataset
    pantallas_texto = _texto_pantallas(pantallas)

    if idx_actual < idx_minimo:
        costo_recomendado = PRECIOS_PLANES[plan_minimo]
        diferencia_mes = round(costo_recomendado - costo_mensual, 2)
        limite_actual = _texto_pantallas(MAX_PANTALLAS_PLAN[plan])
        return {
            "plan_actual": plan,
            "plan_recomendado": plan_minimo,
            "es_plan_correcto": False,
            "horas_mes": horas_mes,
            "costo_mensual": costo_mensual,
            "costo_por_hora": costo_por_hora,
            "mediana_dataset": mediana_dataset,
            "ahorro_mes": -diferencia_mes,
            "ahorro_anio": round(-diferencia_mes * 12, 2),
            "motivo": (
                f"El plan {plan} solo permite {limite_actual}, y necesitas {pantallas}. "
                f"Para ver sin cortes tendrías que pasar a {plan_minimo} (${diferencia_mes:.2f} más al mes)."
            ),
        }

    if idx_actual > idx_minimo:
        costo_recomendado = PRECIOS_PLANES[plan_minimo]
        ahorro_mes = round(costo_mensual - costo_recomendado, 2)
        ahorro_anio = round(ahorro_mes * 12, 2)
        if paga_mas_que_mediana:
            motivo = (
                f"Para {pantallas_texto} te alcanza con {plan_minimo}. Además, pagas ${costo_por_hora:.2f} "
                f"por hora, por encima de lo habitual en {plan} (${mediana_dataset:.2f}/h). "
                f"Bajando a {plan_minimo} ahorras ${ahorro_mes:.2f} al mes."
            )
        else:
            motivo = (
                f"Aprovechas bien las horas (${costo_por_hora:.2f}/h frente a ${mediana_dataset:.2f}/h de referencia), "
                f"pero con {pantallas_texto} estás pagando pantallas de más. "
                f"Si no necesitas la calidad extra de {plan}, puedes bajar a {plan_minimo} y ahorrar ${ahorro_mes:.2f} al mes."
            )
        return {
            "plan_actual": plan,
            "plan_recomendado": plan_minimo,
            "es_plan_correcto": False,
            "horas_mes": horas_mes,
            "costo_mensual": costo_mensual,
            "costo_por_hora": costo_por_hora,
            "mediana_dataset": mediana_dataset,
            "ahorro_mes": ahorro_mes,
            "ahorro_anio": ahorro_anio,
            "motivo": motivo,
        }

    # idx_actual == idx_minimo: las pantallas simultáneas coinciden con el plan actual
    if not paga_mas_que_mediana:
        return {
            "plan_actual": plan,
            "plan_recomendado": plan,
            "es_plan_correcto": True,
            "horas_mes": horas_mes,
            "costo_mensual": costo_mensual,
            "costo_por_hora": costo_por_hora,
            "mediana_dataset": mediana_dataset,
            "ahorro_mes": 0.0,
            "ahorro_anio": 0.0,
            "motivo": (
                f"{plan} se ajusta a {pantallas_texto} y pagas ${costo_por_hora:.2f} por hora, "
                f"en línea con lo habitual en este plan (${mediana_dataset:.2f}/h)."
            ),
        }

    if plan == "Basic":
        return {
            "plan_actual": plan,
            "plan_recomendado": "Basic (uso bajo)",
            "es_plan_correcto": False,
            "horas_mes": horas_mes,
            "costo_mensual": costo_mensual,
            "costo_por_hora": costo_por_hora,
            "mediana_dataset": mediana_dataset,
            "ahorro_mes": costo_mensual,
            "ahorro_anio": round(costo_mensual * 12, 2),
            "motivo": (
                f"Ya tienes el plan más barato, pero cada hora vista te cuesta ${costo_por_hora:.2f} "
                f"(lo habitual en Basic es ${mediana_dataset:.2f}/h). Si lo ves poco, vale la pena pensar en pausarlo."
            ),
        }

    plan_inferior = ORDEN_PLANES[idx_actual - 1]
    ahorro_mes = round(costo_mensual - PRECIOS_PLANES[plan_inferior], 2)
    return {
        "plan_actual": plan,
        "plan_recomendado": plan,
        "es_plan_correcto": False,
        "horas_mes": horas_mes,
        "costo_mensual": costo_mensual,
        "costo_por_hora": costo_por_hora,
        "mediana_dataset": mediana_dataset,
        "ahorro_mes": ahorro_mes,
        "ahorro_anio": round(ahorro_mes * 12, 2),
        "motivo": (
            f"Necesitas {plan} para ver en {pantallas_texto}, pero pagas ${costo_por_hora:.2f} por hora "
            f"(lo habitual es ${mediana_dataset:.2f}/h). Si pueden organizarse para usar menos pantallas a la vez "
            f"y bajar a {plan_inferior}, ahorrarías ${ahorro_mes:.2f} al mes."
        ),
    }


def _pedir_plan():
    print("\n¿Qué plan tienes ahora?")
    print("  1. Basic ($7.99/mes, hasta 1 pantalla simultánea)")
    print("  2. Standard ($12.99/mes, hasta 2 pantallas simultáneas)")
    print("  3. Premium ($15.99/mes, hasta 4 pantallas simultáneas)")

    while True:
        opcion = input("Elige 1, 2 o 3: ").strip()
        if opcion == "1":
            return "Basic"
        elif opcion == "2":
            return "Standard"
        elif opcion == "3":
            return "Premium"
        else:
            print("Esa opción no existe. Escribe 1, 2 o 3.")


def _pedir_horas_semana():
    while True:
        entrada = input("¿Cuántas horas a la semana ves Netflix?: ")
        entrada = entrada.strip()
        entrada = entrada.replace(",", ".")

        try:
            horas = float(entrada)
            if horas >= 0:
                return horas
            else:
                print("Escribe 0 o un número mayor.")
        except ValueError:
            print("Escribe un número válido, por ejemplo 5 o 7.5.")


def _pedir_pantallas():
    while True:
        entrada = input("¿Cuántas pantallas ven Netflix al mismo tiempo? (1 a 4): ")
        entrada = entrada.strip()

        try:
            pantallas = int(entrada)
            if pantallas >= 1 and pantallas <= 4:
                return pantallas
            else:
                print("Escribe un número entero del 1 al 4.")
        except ValueError:
            print("Escribe un número entero del 1 al 4.")


def _mostrar_resultado(resultado):
    plan_actual = resultado["plan_actual"]
    costo_mensual = resultado["costo_mensual"]
    plan_recomendado = resultado["plan_recomendado"]
    horas_mes = resultado["horas_mes"]
    costo_por_hora = resultado["costo_por_hora"]
    mediana = resultado["mediana_dataset"]
    ahorro_mes = resultado["ahorro_mes"]
    ahorro_anio = resultado["ahorro_anio"]
    motivo = resultado["motivo"]

    if resultado["es_plan_correcto"] == True:
        print("\nTu plan actual es adecuado.")
    else:
        print("\nEste plan no es el que más te conviene.")

    print(f"Plan actual: {plan_actual} (${costo_mensual:.2f}/mes)")
    print(f"Recomendación: {plan_recomendado}")
    print(f"Uso estimado: {horas_mes:.2f} horas al mes")

    if costo_por_hora != None:
        print(
            f"Costo por hora: ${costo_por_hora:.2f}/h (referencia en {plan_actual}: ${mediana:.2f}/h)"
        )
    else:
        print(
            f"Costo por hora: sin uso (referencia en {plan_actual}: ${mediana:.2f}/h)"
        )

    if ahorro_mes > 0:
        print(f"Ahorro estimado: ${ahorro_mes:.2f}/mes (${ahorro_anio:.2f}/año)")

    print(f"\n{motivo}")


def menu_interactivo(df):
    while True:
        print("\nEvaluador de plan de Netflix")
        print("1. Revisar si pago el plan correcto")
        print("2. Ver valores de referencia por plan")
        print("3. Salir")

        opcion = input("Elige una opción (1-3): ")
        opcion = opcion.strip()

        if opcion == "1":
            plan = _pedir_plan()
            horas_semana = _pedir_horas_semana()
            pantallas = _pedir_pantallas()
            resultado = evaluar_plan(df, plan, horas_semana, pantallas)
            _mostrar_resultado(resultado)

        elif opcion == "2":
            columnas = ["horas_mes", "costo_por_hora", "dispositivos"]
            resumen = df.groupby("plan")[columnas].median()
            resumen = resumen.round(2)

            print("\nValores típicos de otros usuarios por plan (mediana):")
            print(resumen)

        elif opcion == "3":
            print("Listo, hasta pronto.")
            break

        else:
            print("Esa opción no existe. Elige 1, 2 o 3.")


df = limpiar_datos(df_original[columnas_utiles])
df = calcular_metricas(df)

if __name__ == "__main__":
    menu_interactivo(df)
