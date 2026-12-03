# Este script tiene como proposito mostrar una parte de la estrutura que pretendemos establecer
# creamos listas encadenadas a diccionarios, donde establecemos los ingredientes y sus caracteristicas
# en cada key establecemos el nombre de las caracteristicas del alimento escogido
# si notamos, cuando hablamos de los nutrientes de cada alimento, encadenamos el diccionario
# a otro diccionario mas pequeno donde cada una de las keys de ese diccionario mas pequeno
# habla de la informacion nutricional de cada alimento
# las variables para conocer el inventario de alimentos son:
# las cantidades disponibles, precio (en este caso 100 gramos para tener una medida estandarizada, sin embargo
# dependera de la calidad de la data que encontremos), dias que quedan para vencerse e informacion nutricional

inventario_casa = [
    {
        "ingrediente": "pollo",
        "cantidad_disponible": 1000,  
        "precio_por_100g": 0.85,      
        "dias_para_vencer": 2,        
        "informacion_nutricional": {"calorias": 165, "proteinas": 31, "carbohidratos": 0, "grasas": 3.6}
    },
    {
        "ingrediente": "arroz",
        "cantidad_disponible": 2000,
        "precio_por_100g": 0.20,
        "dias_para_vencer": 180,
        "informacion_nutricional": {"calorias": 130, "proteinas": 2.7, "carbohidratos": 28, "grasas": 0.3}
    },
    {
        "ingrediente": "tomate",
        "cantidad_disponible": 500,
        "precio_por_100g": 0.30,
        "dias_para_vencer": 3,        
        "informacion_nutricional": {"calorias": 18, "proteinas": 0.9, "carbohidratos": 3.9, "grasas": 0.2}
    },
    {
        "ingrediente": "aceite",
        "cantidad_disponible": 800,
        "precio_por_100g": 0.50,
        "dias_para_vencer": 90,
        "informacion_nutricional": {"calorias": 884, "proteinas": 0, "carbohidratos": 0, "grasas": 100}
    }
]

# Aqui hacemos una precision
# disenamos una lista que actue como recetario y no agrupamos el inventario de alimentos dentro del recetario para permitir 
#que las funciones de busqueda relacionen uno con el otro, o sea, que ingredientes tengo en la casa que coincidan con los ingredientes requeridos por cada receta
# como vemos, se evidencia en la encadenacion del diccionario de ingredientes por persona dentro del recetario. 
recetario = [
    {
        "nombre": "Arroz con Pollo y Tomate",
        "ingredientes_por_persona": {
            "pollo": 150,
            "arroz": 100,
            "tomate": 80,
            "aceite": 15
        }
    },
    {
        "nombre": "Pollo a la Plancha con Ensalada de Tomate",
        "ingredientes_por_persona": {
            "pollo": 200,
            "tomate": 150,
            "aceite": 10
        }
    }
]
# una vez que diferenciamos el recetario del inventario, establecemos las funciones
# como trabajamos con una lista que encadena un diccionario, la idea de buscar los nombres de los alimentos y datos relevantes 
#se mantienen con la estrcutura key:item, donde el item es el nombre de lo que hay en el inventario, mientras que key es la especie de identificador de la columna o caracteristica
#de ese orden
def buscar_en_inventario(nombre_ingrediente, inventario):
    #en este caso, la funcion busca retornar todos los ingredientes que esten en el comentario
    #para todo item que este en el inventario, si el nombre de nuestro ingrediente esta en el inventario, pues lo retornaremos definitivamente o en este caso, lo devolveremos
    #siempre que cumpla la condicion establecida
    #es preciso indicar que esto presenta un cuello de botella, si los caracteres no son iguales al que esta en la lista, puede que no devuelva ese ingrediente
    for item in inventario:
        if item["ingrediente"] == nombre_ingrediente:
            return item
    return None

#esta funcion lo que hace es determinar que productos estan por vencerse
#nosotros definimos el umbral de vencimiento, para que se consuman los alimentos en buen estado, en un rango de 10 dias
# imprimimos la indicacion, o sea, la lista o rango de productos que estan por vencerse 
def alerta_vencimiento(inventario, umbral_dias=10):
    print(f"\n El producto se vence en menos de {umbral_dias} días)")
    #creamos una lista vacia donde se guardaran los alimentos por vencerse al correr el return
    por_vencer = []
    for item in inventario:
        #al igual que en el caso anterior, usamos el item para identificar la columna que caracteriza a la fecha de vencimiento, donde indicamos que para
        #decidir que esta por vencerse debe ser un rango menor o igual al umbral de dias
        if item["dias_para_vencer"] <= umbral_dias:
            #si cumple la condicion, se imprimen los ingredientes indicando que se vence en una cantidad especifica de dias e identificando cuanto queda de cada uni
            print(f" {item['ingrediente'].capitalize()}: vence en {item['dias_para_vencer']} días (Quedan {item['cantidad_disponible']}g).")
            #al final, metemos cada uno de los resultados que cumplan con la condicion en una lista, usando append. Es como el que recoge los productos y los mete en la bolsa
            # al final del suoermercado, la cajera le pasa los alimentos facturados y el los mete en la bolsa 
            por_vencer.append(item["ingrediente"])
    return por_vencer

# esta funcion se usa para escalar las cantidades de la receta segun la cantidad de comensales
# como vimos en el recetario, los ingredientes estan encadenados a un diccionario donde cada key es el alimento y su valor es la porcion base para una persona
# aqui creamos un diccionario vacio llamado ingredientes_escalados donde iremos guardando el resultado multiplicado
def calculadora_porciones(receta, num_personas):
    ingredientes_escalados = {}
    # entramos al diccionario interno "ingredientes_por_persona" usando .items() para separar la pareja key:value (ingrediente y cantidad_base)
    # multiplicamos cada cantidad base por el numero de personas y la guardamos bajo la misma key en el nuevo diccionario
    for ingrediente, cantidad_base in receta["ingredientes_por_persona"].items():
        ingredientes_escalados[ingrediente] = cantidad_base * num_personas
    # al finalizar el ciclo, devolvemos el diccionario completo con las medidas exactas que necesitamos para cocinar
    return ingredientes_escalados


# esta funcion es el nucleo de calculo: cruza los ingredientes que pide la receta escalada contra lo que realmente tenemos en el inventario_casa
# definimos variables acumuladoras en cero (costo_total y el diccionario de nutrientes_totales) para ir sumando alimento por alimento
# tambien establecemos una bandera booleana (alcance_inventario = True) asumiendo que si nos alcanza todo, hasta que el ciclo demuestre lo contrario
def calculadora_costos_y_nutrientes(ingredientes_necesarios, inventario):
    
    costo_total = 0.0
    nutrientes_totales = {"calorias": 0.0, "proteinas": 0.0, "carbohidratos": 0.0, "grasas": 0.0}
    alcance_inventario = True
    # creamos esta lista vacia para ir metiendo los nombres de lo que nos falte, igual que una lista de compras de emergencia
    faltantes = []

    # recorremos el diccionario de ingredientes necesarios separando el nombre del alimento y los gramos que pide la receta
    for ingrediente, cant_necesaria in ingredientes_necesarios.items():
        # reutilizamos la primera funcion que creamos para traer todo el diccionario de caracteristicas de ese alimento desde el inventario
        datos_inv = buscar_en_inventario(ingrediente, inventario)
        
        # si la busqueda devuelve None, en este caso significa que ese ingrediente ni siquiera existe en la casa
        # cambiamos la bandera de viabilidad a False, anotamos el faltante en la lista y usamos 'continue' para saltar directo al siguiente ingrediente sin intentar calcular precios sobre algo que no existe
        if datos_inv is None:
            alcance_inventario = False
            faltantes.append(f"{ingrediente} (No tienes nada)")
            continue

        # verificamos la disponibilidad 
        # si el alimento si existe, comparamos la key cantidad_disponible contra lo que pide la receta
        # si tenemos menos de lo necesario, apagamos la viabilidad (False), restamos para saber cuanto nos falta exactamente y lo agregamos a la lista de faltantes
        if datos_inv["cantidad_disponible"] < cant_necesaria:
            alcance_inventario = False
            falta = cant_necesaria - datos_inv["cantidad_disponible"]
            faltantes.append(f"{ingrediente} (Faltan {falta}g)")

        # Calcular factor real, o sea, dividimos tanto el precio como los nutrientes (porque ambos estan en base a 100g)
        # como estandarizamos la base de datos a 100 gramos, dividimos lo que necesitamos entre 100 para sacar una regla de tres sencilla (ej. 150g / 100 = factor 1.5)
        factor = cant_necesaria / 100.0

        #Sumamos los costos
        # multiplicamos el precio estandarizado por nuestro factor y lo vamos acumulando en el costo_total de la receta
        costo_total += datos_inv["precio_por_100g"] * factor

        # sumamos nutrientes
        # entramos al diccionario mas pequeno que esta encadenado dentro del inventario para recorrer cada nutriente (calorias, proteinas, etc.)
        # multiplicamos cada valor base por el factor y lo vamos sumando a su respectiva key en nuestro acumulador nutrientes_totales
        for nut, valor_100g in datos_inv["informacion_nutricional"].items():
            nutrientes_totales[nut] += valor_100g * factor

    # Redondear resultados para limpieza visual
    # usamos round() para evitar decimales infinitos propios de los calculos flotantes en Python (2 decimales para dinero, 1 para gramos/calorias)
    costo_total = round(costo_total, 2)
    for nut in nutrientes_totales:
        nutrientes_totales[nut] = round(nutrientes_totales[nut], 1)

    # finalmente, guardamos todos los resultados en un diccionario de salida para que la funcion principal los lea de forma ordenada
    return {
        "viabilidad": alcance_inventario,
        "faltantes": faltantes,
        "costo_total": costo_total,
        "nutrientes": nutrientes_totales
    }


# esta es la funcion que administraria el inventario y el recetario conecta todas las piezas anteriores para tomar decisiones reales 
# segun las personas y el dinero disponible
def ejecutar_recrefood(personas, presupuesto_maximo):
    print(f"Recrefood: planificar recetas para {personas} persona(s) | presupuesto: ${presupuesto_maximo}")
    
    # Aqui establecemos prioridades, debemos revisar cual es la prioridad de gasto
    # llamamos a la alerta de vencimiento bajando el umbral a 3 dias y guardamos la lista de alimentos criticos en la variable 'urgentes'
    urgentes = alerta_vencimiento(inventario_casa, umbral_dias=3)

    # evaluamos recetas
    # recorremos la lista del recetario; cada 'receta' es un diccionario independiente que vamos a someter a prueba
    print("\nEvaluacion de recetas")
    for receta in recetario:
        print(f"\nReceta: {receta['nombre']}")
        
        # calculamos porciones
        # pasamos la receta actual y el numero de personas para obtener el diccionario con los gramos exactos requeridos
        cantidades = calculadora_porciones(receta, personas)
        print(f"  -> Ingredientes requeridos: {cantidades}")
        
        # Calcular costos, nutrientes y viabilidad
        # cruzamos esas cantidades contra el inventario y guardamos el diccionario de diagnostico en la variable 'analisis'
        analisis = calculadora_costos_y_nutrientes(cantidades, inventario_casa)
        
        # Verificar si aprovecha alimentos por vencer
        # usamos una comprension de lista para filtrar que ingredientes de esta receta coinciden con la lista de 'urgentes' que sacamos en el Paso 1
        aprovecha_urgentes = [ing for ing in cantidades if ing in urgentes]
        
        # mostramos resultados
        # extraemos los valores del diccionario 'analisis' usando sus keys para imprimir el resumen financiero y nutricional
        print(f"  -> Costo estimado: ${analisis['costo_total']} (Por persona: ${round(analisis['costo_total']/personas, 2)})")
        print(f"  -> Nutrientes totales: {analisis['nutrientes']}")
        
        # aplicamos la logica de descarte en cascada: primero revisamos si alcanzan los ingredientes fisicos; si alcanzan, revisamos si alcanza el dinero; y si pasa ambos filtros, aprobamos la receta
        if not analisis["viabilidad"]:
            print(f" Falta de ingredientes: {', '.join(analisis['faltantes'])}")
        elif analisis["costo_total"] > presupuesto_maximo:
            print(f" Esta por encima de tu presupuesto por ${round(analisis['costo_total'] - presupuesto_maximo, 2)}")
        else:
            print(f" Receta viable, use los alimentos proximos a vencerse: {aprovecha_urgentes}")


# este bloque asegura que el programa principal solo se ejecute cuando corremos este archivo directamente 
# y no si lo importamos como modulo desde otro script
if __name__ == "__main__":
    # arrancamos la simulacion pidiendo comida para 4 personas con un tope de 6 dolares
    ejecutar_recrefood(personas=10, presupuesto_maximo=26.00)