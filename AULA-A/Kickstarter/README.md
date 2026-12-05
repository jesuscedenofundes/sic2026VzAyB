# SmartCrono

**Optimización y análisis combinatorio de horarios universitarios sin colisiones**

## Planteamiento del problema
En la planificación académica universitaria, cruzar manualmente matrices de horarios, pensums por semestre, disponibilidad docente y aulas disponibles dificulta detectar choques de horario o aula y saber cuántas combinaciones de clases sin colisiones existen realmente. Estos solapamientos afectan a múltiples secciones y asignaturas, lo que puede obligar a los estudiantes a dejar materias por fuera y retrasar su avance académico, además de demandar horas de revisión manual a coordinación.

**Alcance:** El proyecto se enfoca en el análisis combinatorio, diagnóstico y visualización de combinaciones válidas y conflictos de horario o aula para apoyar la toma de decisiones y la corrección de ofertas académicas, sin modificar directamente sistemas oficiales de inscripción ni asignar horarios de forma automática.

## Objetivos

### Objetivo general
Evaluar todas las combinaciones de secciones por semestre y carrera —cruzando docentes, materias, bloques horarios, aulas y pensums— para detectar colisiones y orientar ajustes que permitan ofrecer opciones de horario sin cruces.

### Objetivos específicos
* Limpiar, normalizar y estructurar los datos de entrada en tablas para validar asignaturas, secciones, docentes y aulas.
* Evaluar las combinaciones de secciones por semestre y carrera para cuantificar opciones válidas y detectar solapamientos de tiempo o espacio.
* Generar visualizaciones claras (mallas horarias semanales y paneles estadísticos) que respalden el diagnóstico y la corrección de horarios.

## Herramientas utilizadas
El prototipo fue desarrollado utilizando lo aprendido en el módulo de Python del programa **Samsung Innovation Campus (SIC)**:
* **Python** (módulos nativos como `csv` y `os` para lectura de archivos en bruto, normalización de texto y gestión de rutas de salida).
* **Pandas** para estructurar, filtrar y agrupar horarios, pensums, docentes y aulas por carrera y semestre.
* **NumPy** para soporte numérico, escalas gráficas y mapas de calor de conflictos.
* **Matplotlib** para construir los paneles estadísticos, mallas horarias semanales y mapas de calor por día y bloque.
* **Google Colab** como entorno en la nube para pruebas, ejecución y trabajo colaborativo con archivos CSV.

## Resultados y funcionalidad
**SmartCrono** procesa los archivos de pensums y oferta de secciones para determinar cuántas combinaciones libres de colisiones existen en un semestre y dónde se concentran los conflictos. Entre sus salidas principales se encuentran:
* **Mallas horarias semanales sin colisiones:** permiten visualizar distribuciones válidas por día, bloque horario, aula y docente (por ejemplo, escenarios con 0 % de solapamiento).
* **Paneles estadísticos y mapas de calor:** muestran la proporción de combinaciones válidas frente a las conflictivas, identifican cuellos de botella (como materias con una sola sección ofertada) y señalan qué días y franjas horarias concentran mayor cantidad de choques para anticipar ajustes antes de la inscripción.

## Valor, métrica clave y próximos pasos
* **Valor e impacto:** Ahorra tiempo de revisión manual a la coordinación académica y ayuda a los estudiantes a planificar su carga académica sin cruces, requiriendo únicamente datos de entrada ordenados y actualizados.
* **Métrica principal:** Incrementar los semestres con opciones válidas al 0 % de colisión y reducir el porcentaje de combinaciones con choque tras aplicar ajustes.
* **Trabajo futuro:** Incorporar criterios de prioridad ante choques inevitables (abrir secciones, cambiar aulas o mover bloques), manejar casos irregulares o semestres superiores y conectar la entrada de datos con fuentes académicas actualizadas.

## Equipo — Kickstarter
* **Rubén Guerra:** Coordinación
* **Aktham Abou:** Análisis en Python
* **Richard Ortega:** Búsqueda y limpieza de datos
* **Alan Gámez:** Visualizaciones
* **Luis López:** Documentación / Pitch