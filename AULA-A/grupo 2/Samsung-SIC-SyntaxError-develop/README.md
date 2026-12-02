## Nombre del proyecto
**Nombre del equipo:** SyntaxError
**Nombre del Proyecto:** Proyecto FIRE
## Nombre de integrantes y roles

| Nombre de los integrantes | Papel o rol a desempeñar en el equipo |
|---------------------------|---------------------------------------|
| Abraham Másques           | Project Manager                       |
| Andrea Gutiérrez          | Database                              |
| Andrew Astudillo          | Storytelling                          |
| Jesús Hernández           | Data Wrangler                         |
| Michelle Sayas            | Data Wrangler                         | 


## Descripción del proyecto
>Describa de qué tratará el proyecto desarrollado. Indique los objetivos, explique el problema que desean resolver (incluya cualquier dato que pueda respaldar que este problema existe) y el abordaje general para solucionarlo. (Por favor, sean claros y expliquen lo solicitado en este punto)

### Problema que queremos explorar

Las organizaciones que atienden a población migrante necesitan planificar la demanda de servicios con información útil. El equipo plantea como hipótesis que la información disponible para esa planificación es limitada o dispersa; esta afirmación debe validarse con fuentes confiables y entrevistas antes de presentarla como un hecho sobre Venezuela.

### Primera fase: prototipo académico

FIRE será un notebook que combina dos componentes **separados**:

1. **Análisis histórico:** explora los flujos bilaterales anuales estimados hacia y desde Venezuela en `data/annual_flow_estimates_v1.0.csv`, desglosados por país y sexo.
2. **Registro de demostración:** genera y permite agregar perfiles completamente sintéticos para probar una estructura de registro, filtros, resúmenes y visualizaciones.

El notebook incluye una comparación exploratoria entre una media móvil de tres años y una tendencia lineal evaluada con una separación temporal. Sus escenarios sirven para discutir planificación, no son predicciones oficiales ni un conteo de personas. El registro simulado no se deriva de individuos del CSV: este no contiene nombres ni edades.

**Propuesta de valor a validar:** ayudar a ONG, instituciones públicas o proveedores de servicios a planificar capacidad de atención mediante indicadores agregados y un flujo de registro voluntario que, en una etapa futura, tendría que diseñarse con protecciones adecuadas. FIRE no venderá datos personales.

**Entregable de esta fase:** [`notebooks/01_prototipo_FIRE.ipynb`](./notebooks/01_prototipo_FIRE.ipynb), con las funciones reutilizables de [`fire_prototipo.py`](./fire_prototipo.py). Requiere Python 3.9 o posterior y el CSV fuente dentro de `data/`. El archivo fuente está excluido del control de versiones por su tamaño; se debe documentar su procedencia y metodología antes de distribuir resultados.

### Qué queda fuera de esta fase

- Registro de personas reales, datos de contacto o documentos de identidad.
- OCR, geolocalización, mapas de personas en tiempo real, autenticación, base de datos o despliegue web.
- Clasificación del estatus migratorio con efectos legales, asignación individual de empleo, salud o asesoría.
- Afirmar que los escenarios del notebook representan el futuro o el número de personas únicas.

La visión a largo plazo podría estudiar herramientas digitales de orientación e inserción, pero requiere investigación con las comunidades, consentimiento informado, validación legal y controles de seguridad antes de manejar datos personales.

### 1. ¿Qué valor está generando su idea (ambiental, social, financiero, etc.)?

- **Social (visión futura):** facilitar el acceso voluntario a servicios de apoyo.

- **Institucional:** los flujos agregados pueden servir como referencia para conversar sobre capacidad y planificación de servicios.

- **Económico (hipótesis):** una organización podría valorar una herramienta que ayude a planificar atención y orientar servicios; la disposición a pagar debe validarse.

### 2. ¿Existen consideraciones que deban tenerse en cuenta para la comunidad (¿la gente amará esta idea, tendrá que acostumbrarse a ella, afecta negativamente a algunas personas)?

**Riesgo a investigar:** algunas personas migrantes, en especial quienes temen consecuencias por su situación o documentación, podrían desconfiar de compartir ubicación o datos personales. La confianza, el consentimiento y las garantías de uso deben validarse con la comunidad antes de proponer un registro real.

### 3. ¿Cómo impactaría esto a la comunidad (positiva o negativamente)?
- **Positivo esperado, aún no validado:** mejor planificación de servicios y orientación voluntaria hacia apoyos.

- **Negativo:** Riesgo de filtración de datos sensibles o tensión social si los mapas se hacen públicos sin filtro.

En el prototipo académico no se recopilarán datos personales reales ni se publicarán mapas de individuos.

### 4. ¿Existen preguntas pendientes y/o supuestos que puedan responder sobre su idea?
- Que los migrantes querrán registrarse voluntariamente.

- Que las empresas aceptarán documentos extranjeros o vencidos para contratar.

- Que los usuarios tienen celular con cámara e internet.

### 5. ¿Cuáles son las preguntas más importantes sin responder o las dudas pendientes que deberían resolverse antes de desarrollar más esta idea?
- ¿Qué ley protege estos datos y quién los resguardará?

- ¿Qué beneficio inmediato recibirá el migrante para motivarlo a registrarse?

- ¿Qué organizaciones tienen esta necesidad, qué herramientas usan hoy y quién aprobaría o financiaría un piloto?
- ¿Cuál es la fuente y metodología exacta de las estimaciones del CSV, y qué significan sus flujos anuales?

### 6. ¿Cuál es el objetivo principal y/o métrica que intenta impactar con esta prueba (por ejemplo: compras, valor promedio de pedido, envíos de formularios de contacto, etc.)?
- Demostrar un flujo de registro y análisis usando únicamente perfiles sintéticos y estimaciones agregadas.

- **Métricas de esta fase:** que el notebook cargue y filtre el CSV, produzca los gráficos, genere perfiles reproducibles y permita agregar un perfil sintético.
- **Métrica futura, solo con un piloto autorizado:** porcentaje de participantes voluntarios que acceden a un servicio pertinente en un plazo acordado.

## Cómo ejecutar el prototipo

1. Coloca `annual_flow_estimates_v1.0.csv` dentro de `data/` (no se sube al repositorio).
2. Crea un entorno e instala dependencias: `python -m venv .venv` y luego `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.
3. Abre `notebooks/01_prototipo_FIRE.ipynb` en VS Code y selecciona el kernel `.venv`.
4. Ejecuta las celdas en orden. Se generará `data/registro_sintetico_demo.csv`, con perfiles ficticios.

La procedencia y licencia del CSV deben verificarse y citarse antes de compartir resultados fuera del equipo.
