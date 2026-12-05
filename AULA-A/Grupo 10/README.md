# StudyOptimizer

Prototipo en Python para la organización de registros estudiantiles y la planificación de horas de refuerzo académico bajo restricciones de tiempo, comparando estrategias algorítmicas **Greedy** y **Backtracking**.

## Planteamiento del problema

En muchos entornos educativos, las horas disponibles para tutorías o refuerzo académico son limitadas y se asignan sin un criterio estructurado. Al trabajar con registros reales de 395 estudiantes (`datos_rendimiento.csv`), se observa que existen grupos con diferencias claras en calificaciones promedio, fallos previos y ausencias (por ejemplo, 4 de los 14 segmentos estudiantiles presentan promedios por debajo de 10/20). Sin una herramienta que organice estos datos y evalúe combinaciones posibles dentro de un límite de horas, es fácil desperdiciar tiempo disponible o atender menos urgencia de la posible.

## Objetivos

- Cargar, limpiar y manipular registros académicos desde un archivo CSV utilizando `pandas`.
- Organizar los datos en estructuras nativas de Python (clases, listas, tuplas, diccionarios y conjuntos) para modelar grupos prioritarios con costo en horas y nivel de urgencia.
- Implementar y comparar un algoritmo **Greedy** frente a una búsqueda recursiva con **Backtracking** y poda bajo distintos límites de presupuesto horario.
- Presentar resúmenes descriptivos y la comparación de ambos algoritmos mediante consola interactiva y gráficas en `matplotlib`.

## Herramientas utilizadas

- **Lenguaje:** Python 3
- **Manipulación de datos:** `pandas`
- **Visualización:** `matplotlib`
- **Módulos estándar:** `time`
- **Conceptos aplicados:** Programación modular, clases (`BloqueEstudio`), listas, tuplas, diccionarios, conjuntos, funciones `lambda`/`map`/`filter`, algoritmo Greedy y recursión con Backtracking.

## Estructura del repositorio

- `main.py`: Programa principal con carga/limpieza de datos, menú interactivo, algoritmos de optimización y generación de gráficas.
- `datos_rendimiento.csv`: Base de datos con registros de rendimiento estudiantil (395 filas).
- `comparacion_studyoptimizer.png`: Panel visual con los resúmenes por estudio, zona y la comparación Greedy vs. Backtracking.
- `requirements.txt`: Dependencias necesarias para ejecutar el proyecto.
- `README.md`: Documentación general del proyecto.

## Cómo ejecutarlo

1. Instalar las dependencias:
   ```bash
   pip install -r requirements.txt