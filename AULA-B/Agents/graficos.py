import matplotlib.pyplot as plt
from main import df, MAX_PANTALLAS_PLAN


def contar_estados_planes(datos):
    medianas = {}
    for plan in ["Basic", "Standard", "Premium"]:
        usuarios_plan = datos[datos["plan"] == plan]
        medianas[plan] = usuarios_plan["costo_por_hora"].median()

    pagando_de_mas = 0
    plan_correcto = 0
    necesita_subir = 0

    for plan, horas, costo_hora, dispositivos in zip(
        datos["plan"], datos["horas_mes"], datos["costo_por_hora"], datos["dispositivos"]
    ):
        max_pantallas = MAX_PANTALLAS_PLAN[plan]

        if horas == 0:
            pagando_de_mas += 1
        elif dispositivos > max_pantallas:
            necesita_subir += 1
        elif plan == "Standard" and dispositivos <= 1:
            pagando_de_mas += 1
        elif plan == "Premium" and dispositivos <= 2:
            pagando_de_mas += 1
        elif costo_hora > medianas[plan]:
            pagando_de_mas += 1
        else:
            plan_correcto += 1

    return pagando_de_mas, plan_correcto, necesita_subir


def grafico_barras(pagando_de_mas, plan_correcto, necesita_subir):
    categorias = ["Pagando de más", "Plan correcto", "Necesita subir"]
    cantidades = [pagando_de_mas, plan_correcto, necesita_subir]
    colores = ["red", "green", "orange"]

    plt.figure(figsize=(7, 5))
    plt.bar(categorias, cantidades, color=colores)
    plt.title("Usuarios según el uso de su plan de Netflix")
    plt.xlabel("Estado del plan")
    plt.ylabel("Cantidad de usuarios")
    plt.savefig("grafico_barras.png")
    plt.show()


def grafico_torta(pagando_de_mas, plan_correcto, necesita_subir):
    categorias = ["Pagando de más", "Plan correcto", "Necesita subir"]
    cantidades = [pagando_de_mas, plan_correcto, necesita_subir]
    colores = ["red", "green", "orange"]

    plt.figure(figsize=(6, 6))
    plt.pie(cantidades, labels=categorias, colors=colores, autopct="%1.1f%%")
    plt.title("Porcentaje de usuarios por estado del plan")
    plt.savefig("grafico_torta.png")
    plt.show()


def mostrar_graficos():
    pagando_de_mas, plan_correcto, necesita_subir = contar_estados_planes(df)

    print("Resumen de usuarios:")
    print("Pagando de más:", pagando_de_mas)
    print("Plan correcto:", plan_correcto)
    print("Necesita subir:", necesita_subir)

    grafico_barras(pagando_de_mas, plan_correcto, necesita_subir)
    grafico_torta(pagando_de_mas, plan_correcto, necesita_subir)


if __name__ == "__main__":
    mostrar_graficos()
