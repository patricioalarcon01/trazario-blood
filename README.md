# Trazario Blood

### Desafío UC · Backend e Integraciones · Problema 2

**Banco de sangre: que no se venza ni falte**

[![Verificar Trazario Blood](https://github.com/patricioalarcon01/trazario-blood/actions/workflows/pruebas.yml/badge.svg)](https://github.com/patricioalarcon01/trazario-blood/actions/workflows/pruebas.yml)

Trazario Blood es una solución tecnológica orientada a la gestión, trazabilidad y control operacional de hemocomponentes, desarrollada para el banco de sangre ficticio del Hospital Aurora.

Su objetivo es reducir las pérdidas por vencimiento, prevenir situaciones de desabastecimiento, optimizar la utilización de unidades compatibles y proporcionar información verificable para la toma de decisiones.

La solución incorpora interoperabilidad sanitaria mediante HL7 FHIR R4, GS1, ISBT 128, LOINC y los catálogos proporcionados de la Norma Técnica N.º 231.

El proyecto utiliza exclusivamente datos ficticios y las reglas de negocio definidas por el desafío.

---

## 1. Resumen de resultados

| Indicador | Resultado |
|---|---:|
| Historias de usuario implementadas | 5/5 |
| Reglas de negocio implementadas | 8/8 |
| Criterios de aceptación aprobados | 7/7 |
| Funcionalidades adicionales solicitadas | 3/3 |
| Pruebas automatizadas en SQLite | 109 aprobadas |
| Pruebas automatizadas en PostgreSQL | 109 aprobadas |
| Pruebas fallidas | 0 |
| Cobertura combinada de líneas | 99,79 % |
| Cobertura combinada de ramas | 98,59 % |
| Cobertura del módulo de alertas | 100 % |
| Asignaciones duplicadas observadas | 0 |
| Integración continua GitHub Actions | Exitosa |
| Validación de Docker Compose | Exitosa en integración continua |

Las cifras de cobertura corresponden a las ejecuciones locales combinadas de las pruebas y ensayos de carga sobre ambos motores de base de datos.

### Documentación complementaria

- [Arquitectura y diagramas](ARQUITECTURA.md)
- [Validación y evidencia de pruebas](VALIDACION.md)
- [Interoperabilidad sanitaria](INTEROPERABILIDAD.md)
- [Guía de instalación para Windows](WINDOWS.md)
- [Resultados de la simulación](resultados.json)
- [Contrato OpenAPI](openapi.json)
- [Resultados de GitHub Actions](https://github.com/patricioalarcon01/trazario-blood/actions)

---

## 2. Guía rápida para el evaluador

Para facilitar la revisión del proyecto se desarrolló una sección específica de evaluación con escenarios independientes, datos precargados y resultados verificables.

### Evaluación sin ejecutar código

Los siguientes archivos permiten revisar los resultados directamente desde GitHub.

| Archivo | Contenido |
|---|---|
| [evaluacion.json](ejemplos/evaluacion.json) | Criterios de aceptación y escenarios de evaluación |
| [defensa.json](ejemplos/defensa.json) | Solicitud de 30 unidades con disponibilidad de 12 |
| [alertas.json](ejemplos/alertas.json) | Ciclo completo de gestión de alertas |
| [indicadores.json](ejemplos/indicadores.json) | Indicadores operacionales iniciales |
| [resultados.json](resultados.json) | Procesamiento de las solicitudes oficiales |
| [pruebas.txt](pruebas.txt) | Resultados de pruebas automatizadas |
| [metricas.json](informes/metricas.json) | Métricas de cobertura |

### Evaluación interactiva mediante Swagger

Una vez iniciada la API, ingresar a:

**http://127.0.0.1:8000/docs**

Seleccionar la sección **Evaluación UC** y presionar:

**Try it out → Execute**

Los escenarios principales pueden ejecutarse sin ingresar parámetros ni modificar los datos originales.

| Endpoint | Funcionalidad |
|---|---|
| `GET /evaluacion/criterios` | Verifica automáticamente CA1 a CA7 |
| `GET /evaluacion/defensa` | Simula una solicitud de 30 unidades con 12 disponibles |
| `GET /evaluacion/concurrencia` | Simula dos solicitudes simultáneas por una unidad |
| `GET /evaluacion/lote` | Procesa los 40 mensajes oficiales del desafío |
| `GET /evaluacion/impacto` | Evalúa el impacto de modificar el inventario inicial |
| `GET /evaluacion/apoyo` | Simula disponibilidad de apoyo entre establecimientos |
| `GET /evaluacion/alertas` | Demuestra el ciclo de atención y escalamiento de alertas |

Las simulaciones de evaluación son independientes de la base de datos operacional y pueden repetirse sin alterar el inventario activo.

Los formularios operacionales incluyen ejemplos precargados en Swagger para facilitar su utilización.

---

## 3. Problema y objetivos de la solución

El banco de sangre administra su inventario mediante planillas, lo que dificulta la visibilidad de las existencias, la anticipación de vencimientos y la asignación eficiente de hemocomponentes.

La solución aborda los siguientes problemas:

- Vencimiento de unidades sin utilización.
- Desabastecimiento de determinados grupos sanguíneos.
- Utilización innecesaria de sangre O negativo.
- Duplicación de reservas.
- Falta de trazabilidad de los movimientos.
- Dificultad para identificar donantes elegibles.
- Ausencia de información consolidada para la planificación semanal.

### Usuarios considerados

| Usuario | Funcionalidad |
|---|---|
| Tecnólogo médico | Registro de donaciones, inventario, reservas, descartes y alertas |
| Médico solicitante | Solicitud de glóbulos rojos y consulta de disponibilidad |
| Coordinadora de donantes | Identificación y priorización de donantes elegibles |

---

## 4. Arquitectura tecnológica

Se implementó una arquitectura modular que separa la exposición de servicios, las reglas de negocio, la persistencia, la interoperabilidad y el análisis operacional.

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12 |
| Backend | FastAPI |
| Validación de datos | Pydantic |
| Base de datos local | SQLite |
| Base de datos relacional compartida | PostgreSQL |
| Conectividad PostgreSQL | Psycopg |
| Interoperabilidad sanitaria | HL7 FHIR R4 |
| Identificación de establecimientos | GS1 GLN |
| Identificación de hemocomponentes | ISBT 128 |
| Terminología de laboratorio | LOINC |
| Codificación administrativa | Norma Técnica N.º 231 |
| Documentación API | Swagger y OpenAPI |
| Pruebas automatizadas | Pytest |
| Cobertura | Coverage.py |
| Contenedores | Docker y Docker Compose |
| Integración continua | GitHub Actions |
| Control de versiones | GitHub |

### Arquitectura lógica

```mermaid
flowchart TD
    A[Usuarios y sistemas externos] --> B[API FastAPI]
    B --> C[Motor de reglas de negocio]
    B --> D[Interoperabilidad HL7 FHIR R4]
    C --> E[Gestión de inventario y reservas]
    C --> F[Alertas y trazabilidad]
    C --> G[Indicadores y planificación]
    E --> H[(SQLite o PostgreSQL)]
    F --> H
    G --> H
    D --> C
```

### Organización del código

| Archivo | Responsabilidad |
|---|---|
| `api.py` | Exposición y documentación de servicios |
| `banco.py` | Reglas de negocio e inventario |
| `persistencia.py` | Transacciones y acceso a bases de datos |
| `alertas.py` | Gestión de alertas, escalamiento y seguimiento |
| `gestion.py` | Indicadores y simulación operacional |
| `planificacion.py` | Recomendaciones de reposición |
| `intercambio.py` | Interoperabilidad HL7 FHIR R4 |
| `identificacion.py` | Validación de identificadores GS1 e ISBT 128 |
| `evaluacion.py` | Escenarios independientes para el evaluador |
| `demo.py` | Procesamiento de datos oficiales |
| `carga.py` | Pruebas de carga y concurrencia |
| `evidencia.py` | Validación de estructuras de intercambio |

Se eligió una arquitectura modular para mantener la solución comprensible, reproducible y adecuada al alcance del desafío.

---

## 5. Reglas de negocio

### R1. Vida útil de los hemocomponentes

El sistema calcula automáticamente el vencimiento a partir de la fecha de extracción.

| Componente | Vida útil |
|---|---:|
| Glóbulos rojos | 42 días |
| Plaquetas | 5 días |
| Plasma | 365 días |

La fecha calculada se considera el último día utilizable.

Estos valores corresponden exclusivamente a los supuestos del desafío.

### R2. Modelo de estados

```mermaid
stateDiagram-v2
    [*] --> Disponible
    Disponible --> Reservada: Solicitud aceptada
    Reservada --> Transfundida: Confirmación
    Reservada --> Disponible: Liberación a las 24 horas
    Disponible --> Descartada: Vencimiento o baja
    Reservada --> Descartada: Vencimiento o baja
    Transfundida --> [*]
    Descartada --> [*]
```

Las transiciones autorizadas son:

| Estado inicial | Estado siguiente | Condición |
|---|---|---|
| Disponible | Reservada | Solicitud aceptada |
| Reservada | Transfundida | Confirmación de la reserva vigente |
| Reservada | Disponible | Reserva no utilizada durante 24 horas |
| Disponible | Descartada | Vencimiento o baja |
| Reservada | Descartada | Vencimiento o baja |

Las unidades transfundidas y descartadas permanecen en estados terminales.

Cuando coinciden el vencimiento de una unidad y la expiración de su reserva, se prioriza el descarte.

### R3. Compatibilidad sanguínea

Se implementaron las reglas simplificadas de compatibilidad ABO y Rh proporcionadas por el desafío.

| Receptor | Grupos compatibles |
|---|---|
| O− | O− |
| O+ | O+, O− |
| A− | A−, O− |
| A+ | A+, A−, O+, O− |
| B− | B−, O− |
| B+ | B+, B−, O+, O− |
| AB− | AB−, A−, B−, O− |
| AB+ | Todos |

La compatibilidad se aplica exclusivamente a glóbulos rojos.

### R4. Modelo de priorización y FEFO

El algoritmo de asignación utiliza los siguientes criterios:

1. Grupo sanguíneo y factor Rh idénticos al receptor.
2. Otros grupos compatibles que no sean O negativo.
3. O negativo como última alternativa compatible.
4. Dentro de cada categoría se prioriza la unidad con vencimiento más próximo.
5. En caso de empate se utiliza el identificador de la unidad.

Se aplica la estrategia FEFO (First Expired, First Out) para disminuir la exposición a pérdidas por vencimiento.

Para un receptor O negativo se mantiene la prioridad del grupo idéntico.

### R5. Control de vencimientos

Las unidades vencidas se descartan automáticamente al ser evaluadas.

La revisión contempla:

- Inicio del servicio.
- Operaciones sobre el inventario.
- Revisiones periódicas cada 60 segundos.
- Intentos de reserva.
- Intentos de transfusión.

Cada descarte por vencimiento genera un incidente interno que permite registrar su investigación y la confirmación de eliminación física.

### R6. Idempotencia y concurrencia

El sistema utiliza `request_id` como identificador único de la solicitud.

- Una solicitud repetida conserva el resultado original sin generar una segunda reserva.
- Una solicitud con el mismo identificador y datos incompatibles genera un conflicto.
- Dos solicitudes simultáneas no pueden reservar la misma unidad.
- Las reservas múltiples se procesan de manera atómica.
- Una falla durante la operación revierte los cambios de la transacción.

En SQLite se utiliza `BEGIN IMMEDIATE` para controlar las escrituras concurrentes.

En PostgreSQL se utilizan bloqueos transaccionales por identificador de solicitud y bloqueos de filas mediante `SELECT FOR UPDATE`.

Las solicitudes independientes pueden procesarse en paralelo.

Cuando otra transacción obtiene una unidad previamente seleccionada, el sistema vuelve a calcular la asignación según las reglas de compatibilidad y prioridad.

### R7. Alertas de vencimiento y abastecimiento

| Componente | Anticipación |
|---|---:|
| Glóbulos rojos | 3 días o menos |
| Plaquetas | 1 día o menos |
| Plasma | 3 días o menos |

Los umbrales de inventario se cargan desde el archivo original `umbrales.json`.

| Grupo | Stock mínimo |
|---|---:|
| O− | 10 |
| O+ | 25 |
| A+ | 20 |
| A− | 8 |
| B+ | 10 |
| B− | 4 |
| AB+ | 4 |
| AB− | 2 |

El stock disponible excluye las unidades reservadas, transfundidas y descartadas.

### R8. Convocatoria de donantes

La selección de donantes considera:

- Grupo sanguíneo correspondiente al grupo en alerta.
- Última donación realizada hace 90 días o más.
- Ausencia de diferimiento.
- Priorización de quienes llevan más tiempo sin donar.

El sistema entrega una lista ordenada para apoyar la gestión de la coordinadora de donantes.

---

## 6. Gestión de alertas y trazabilidad operacional

Se implementó una bandeja persistente de alertas para centralizar situaciones que requieren intervención del equipo responsable.

### Clasificación por criticidad

| Nivel | Condición | Plazo propuesto |
|---|---|---:|
| 🔴 Crítica | Stock agotado o solicitud rechazada | 15 minutos |
| 🟠 Alta | Vencimiento inmediato o incidente pendiente | 60 minutos |
| 🟡 Preventiva | Stock bajo, vencimiento próximo o riesgo de desabastecimiento | 240 minutos |
| 🔵 Informativa | Liberación de reservas caducadas | 1.440 minutos |
| 🟢 Resuelta | Gestión completada o causa corregida | Historial conservado |

Los plazos corresponden a supuestos operacionales configurables del prototipo.

### Funcionalidades implementadas

- Identificación de alertas por criticidad.
- Registro de fecha y hora de apertura.
- Asignación de responsable.
- Registro de observaciones y acciones realizadas.
- Medición del tiempo transcurrido.
- Escalamiento interno a coordinación.
- Prevención de alertas duplicadas.
- Conservación del historial de gestión.
- Cierre automático cuando desaparece la condición correspondiente.
- Indicadores de cumplimiento de plazos.

Las alertas de inventario permanecen activas mientras exista la condición que las originó.

Los incidentes por vencimiento requieren investigación y confirmación de eliminación para completar su gestión.

### Endpoints de alertas

| Método | Endpoint | Funcionalidad |
|---|---|---|
| GET | `/alertas` | Resumen de abastecimiento y vencimientos |
| GET | `/alertas/bandeja` | Consulta de alertas, prioridades e historial |
| PUT | `/alertas/demanda` | Configuración de demanda semanal hipotética |
| PUT | `/alertas/{uid}/{accion}` | Atención y resolución de alertas |
| GET | `/evaluacion/alertas` | Demostración independiente para el evaluador |

### Ejemplo de escalamiento

El endpoint `/evaluacion/alertas` reproduce el siguiente escenario.

| Hora simulada | Evento |
|---|---|
| 08:00 | Solicitud de 30 unidades O− con 12 disponibles |
| 08:00 | Generación de alerta crítica por déficit de 18 unidades |
| 08:05 | Registro de atención por el responsable |
| 08:15 | Escalamiento interno a coordinación |
| 08:20 | Registro de gestión y cierre de la alerta |

Las 12 unidades permanecen disponibles y la solicitud original conserva su estado rechazado.

El sistema registra la gestión de la alerta sin modificar artificialmente el resultado de la reserva.

Los avisos y escalamientos funcionan dentro del servicio. No se realizan envíos externos ni comunicaciones automáticas a autoridades o donantes.

---

## 7. Interoperabilidad sanitaria y trazabilidad internacional

Trazario Blood incorpora una arquitectura de intercambio de información orientada a facilitar una futura integración con sistemas hospitalarios, laboratorios y establecimientos de salud.

La implementación combina estándares de intercambio, identificación y terminología sanitaria.

| Necesidad | Estándar utilizado |
|---|---|
| Intercambio de información sanitaria | HL7 FHIR R4 |
| Identificación internacional del establecimiento | GS1 GLN |
| Identificación especializada de hemocomponentes | ISBT 128 |
| Terminología de observaciones de laboratorio | LOINC |
| Codificación administrativa nacional | Norma Técnica N.º 231 |

### 7.1. HL7 FHIR R4

Se implementó un adaptador de interoperabilidad basado en HL7 FHIR R4, versión 4.0.1, utilizando recursos estructurados en formato JSON.

FHIR permite representar la información mediante recursos relacionados, facilitando la interpretación de una solicitud y la reconstrucción de su trazabilidad.

| Recurso FHIR | Funcionalidad implementada |
|---|---|
| ServiceRequest | Solicitud de glóbulos rojos |
| Organization | Identificación del establecimiento solicitante |
| Patient | Identificación del receptor mediante su historia clínica |
| Observation | Representación del grupo ABO y factor Rh |
| BiologicallyDerivedProduct | Identificación y disponibilidad individual del hemocomponente |
| DetectedIssue | Registro de incidentes asociados a vencimientos |
| OperationOutcome | Comunicación de errores, conflictos y déficit de inventario |
| Bundle | Agrupación de recursos relacionados |

La implementación permite mantener una relación verificable entre el establecimiento solicitante, el paciente, la solicitud y las unidades asignadas.

### 7.2. GS1 · Identificación de establecimientos

Se incorporó soporte para Global Location Number (GLN), identificador internacional de GS1 destinado a identificar organizaciones y ubicaciones.

La solución permite:

- Incorporar el GLN del establecimiento mediante `CENTRO_GLN`.
- Validar una estructura numérica de 13 dígitos.
- Verificar el dígito de control mediante el algoritmo módulo 10.
- Incorporar el identificador dentro del recurso `Organization` de HL7 FHIR.
- Mantener simultáneamente el código DEIS del establecimiento.

De esta manera, un establecimiento puede conservar su identificación administrativa nacional y disponer de una identificación internacional dentro del intercambio de información.

La validación comprueba la estructura del identificador y su dígito de control. La titularidad y asignación oficial del GLN quedan fuera del alcance del prototipo.

### 7.3. ISBT 128 · Identificación de hemocomponentes

Para la identificación especializada de productos sanguíneos se implementó soporte parcial de ISBT 128.

La solución contempla:

- Donation Identification Number (DIN) de 13 caracteres.
- Código completo de producto de 8 caracteres, incluida su división.
- Validación del subconjunto de formatos admitido.
- Control de unicidad de la combinación DIN y producto.
- Identificación diferenciada de productos procedentes de una misma donación.
- Conservación del identificador original proporcionado por la UC.
- Representación del identificador compuesto en `BiologicallyDerivedProduct` mediante una convención local.

Los identificadores DIN y producto son opcionales. Cuando se utilizan, deben informarse conjuntamente.

Este diseño permite distinguir diferentes hemocomponentes y divisiones asociados a una misma donación.

### 7.4. LOINC · Terminología de laboratorio

Se incorporaron códigos LOINC para representar de manera estandarizada las observaciones relacionadas con el grupo sanguíneo del receptor.

| Código LOINC | Descripción |
|---|---|
| 34530-6 | Panel de grupo sanguíneo ABO y Rh |
| 883-9 | Grupo ABO en sangre |
| 10331-7 | Factor Rh en sangre |

Por ejemplo, un receptor A+ se representa mediante dos componentes diferenciados:

- Grupo ABO: A.
- Factor Rh: positivo.

La información se estructura mediante el recurso `Observation` de HL7 FHIR R4.

Debido a que el desafío proporciona el grupo sanguíneo declarado por el solicitante, se utiliza el estado `unknown` y se conserva la procedencia del dato.

El sistema no atribuye una confirmación de laboratorio que no haya sido realizada.

### 7.5. Norma Técnica N.º 231

Se utilizan los catálogos proporcionados por la organización del desafío para validar:

- Tipo de identificador del paciente.
- Región.
- Comuna.
- Servicio de salud.

El código DEIS se contrasta con el establecimiento ficticio registrado en el paquete de datos.

Las reglas de compatibilidad sanguínea, vida útil y clasificación de hemocomponentes corresponden al enunciado del desafío.

### 7.6. Funcionamiento integrado de los estándares

```mermaid
flowchart TD
    A[Establecimiento solicitante] --> B[Organization - DEIS y GS1 GLN]
    B --> C[ServiceRequest - Solicitud]
    D[Patient - Receptor] --> C
    E[Observation - LOINC ABO y Rh] --> C
    C --> F[Motor de compatibilidad y reservas]
    F --> G[BiologicallyDerivedProduct]
    H[ISBT 128 - DIN y producto] --> G
    G --> I[Bundle FHIR R4]
    C --> I
    G --> J[DetectedIssue - Incidentes]
```

### Ejemplo de trazabilidad interoperable

El establecimiento Hospital Aurora solicita una unidad de glóbulos rojos para un paciente de grupo A+.

1. `ServiceRequest` representa la solicitud.
2. `Organization` identifica al establecimiento solicitante.
3. `Patient` identifica al receptor.
4. `Observation` representa el grupo ABO y Rh mediante LOINC.
5. El motor de reservas verifica compatibilidad, disponibilidad y vencimiento.
6. `BiologicallyDerivedProduct` identifica la unidad seleccionada.
7. `Bundle` reúne los recursos relacionados.

En el ejemplo reproducible `DEMO-01`, correspondiente al paciente ficticio `PAC-1`, el sistema asigna la unidad `U-1084`.

### 7.7. Endpoints de interoperabilidad

| Método | Endpoint | Funcionalidad |
|---|---|---|
| POST | `/intercambio/reservas` | Procesar una solicitud FHIR |
| GET | `/intercambio/solicitudes/{rid}` | Consultar la trazabilidad de una solicitud |
| GET | `/intercambio/inventario` | Exportar inventario e incidentes mediante FHIR |

Las operaciones de intercambio utilizan las mismas reglas de compatibilidad, priorización, idempotencia y consistencia transaccional que la API convencional.

En caso de disponibilidad insuficiente, la respuesta `OperationOutcome` informa la cantidad solicitada, las unidades compatibles disponibles, el déficit y la cantidad reservada.

### 7.8. Validaciones implementadas

- Validación estructural mediante el esquema JSON de HL7 FHIR R4.
- Verificación de referencias internas entre recursos.
- Control de identificadores duplicados.
- Validación del formato y dígito de control del GLN.
- Validación de la combinación DIN y código de producto.
- Verificación de los códigos LOINC utilizados.
- Comprobación de consistencia entre disponibilidad y estado del hemocomponente.
- Validación de errores y solicitudes repetidas.

### 7.9. Alcance de la interoperabilidad

Los datos originales del desafío no incluyen GLN, DIN ni códigos de producto ISBT 128.

La solución conserva los identificadores originales y permite incorporar estos estándares de manera opcional.

El adaptador implementa un conjunto delimitado de operaciones FHIR, recursos y extensiones locales.

Las validaciones realizadas corresponden al alcance académico implementado. No acreditan certificación clínica, homologación institucional, conformidad integral con perfiles nacionales ni conexión efectiva con sistemas hospitalarios externos.

### Evidencia de interoperabilidad

- [Documentación técnica](INTEROPERABILIDAD.md)
- [Solicitud FHIR](ejemplos/solicitud.json)
- [Respuesta FHIR](ejemplos/reserva.json)
- [Inventario interoperable](ejemplos/inventario.json)
- [Pruebas de interoperabilidad](test_intercambio.py)

---

## 8. Indicadores de gestión hospitalaria

Se incorporó un módulo orientado al control de gestión operacional del banco de sangre.

El objetivo es proporcionar información cuantificable sobre disponibilidad, utilización de recursos, cumplimiento de solicitudes y pérdidas por vencimiento.

### Indicadores disponibles

| Indicador | Cálculo o finalidad |
|---|---|
| Nivel de atención | Solicitudes atendidas sobre solicitudes únicas |
| Cobertura de unidades | Unidades asignadas sobre unidades solicitadas |
| Pérdidas por vencimiento | Descartes por vencimiento sobre unidades registradas |
| Utilización de O− | Cantidad de unidades O− asignadas |
| Utilización de O− en otros grupos | Asignaciones compatibles a receptores de otros grupos |
| Brecha de inventario | Diferencia entre stock mínimo y disponible |
| Liberación de reservas | Reservas liberadas por cumplimiento de 24 horas |
| Tiempo de primera atención | Promedio de minutos hasta la atención de alertas |
| Tiempo de resolución | Promedio de minutos hasta el cierre |
| Cumplimiento de alertas | Porcentaje de alertas cerradas dentro del plazo |

Los indicadores de inventario pueden consultarse mediante:

`GET /indicadores`

Los indicadores de gestión de alertas pueden consultarse mediante:

`GET /alertas/bandeja`

Los reintentos de solicitudes se identifican mediante `request_id` para evitar distorsionar los resultados.

Cuando un indicador no dispone de denominador, el sistema devuelve `null`.

---

## 9. Resultados obtenidos con los datos originales

Se procesó el paquete original proporcionado por la UC utilizando como fecha de referencia el 16 de diciembre de 2026.

### Procesamiento del inventario

| Indicador | Resultado |
|---|---:|
| Unidades registradas | 200 |
| Unidades inicialmente disponibles | 126 |
| Unidades vencidas detectadas | 9 |
| Unidades O− vencidas detectadas | 4 |
| Unidades disponibles después de la revisión | 117 |
| Proporción de vencimientos detectados | 4,50 % |

### Procesamiento de solicitudes

| Indicador | Resultado |
|---|---:|
| Mensajes recibidos | 40 |
| Solicitudes únicas | 35 |
| Solicitudes repetidas | 5 |
| Solicitudes aceptadas | 34 |
| Solicitudes rechazadas | 1 |
| Unidades solicitadas | 58 |
| Unidades asignadas | 57 |
| Nivel de atención | 97,14 % |
| Cobertura de unidades | 98,28 % |

La solicitud `REQ-0031` fue rechazada a las 14:12 por falta de unidades O negativo.

### Estado del inventario al cierre de la simulación

| Estado | Unidades |
|---|---:|
| Disponibles | 60 |
| Reservadas | 71 |
| Transfundidas | 42 |
| Descartadas | 27 |
| Total | 200 |

Los resultados corresponden al conjunto de datos académico entregado. La proporción de vencimientos incluye unidades detectadas durante la carga inicial y no constituye una tasa anual de pérdida.

---

## 10. Planificación semanal de abastecimiento

El sistema calcula una recomendación de reposición para cada grupo sanguíneo, considerando:

- Stock disponible.
- Stock mínimo definido.
- Unidades próximas a vencer.
- Reservas vigentes.
- Demanda semanal hipotética.
- Priorización FEFO.

### Modelo base

```text
Reposición sugerida =
máximo(0, stock mínimo + vencimientos previstos - stock disponible)
```

### Modelo con demanda proyectada

```text
Reposición sugerida =
máximo(0, stock mínimo + demanda estimada
       + vencimientos sin utilización - stock disponible)
```

La simulación distribuye el consumo en siete días y aplica FEFO dentro de cada grupo para evitar contabilizar como pérdida una unidad que podría utilizarse antes de vencer.

### Recomendación obtenida al cierre

| Grupo | Disponibles | Reposición sugerida |
|---|---:|---:|
| O− | 0 | 10 |
| O+ | 19 | 6 |
| A+ | 6 | 14 |
| A− | 3 | 5 |
| B+ | 2 | 8 |
| B− | 0 | 4 |
| AB+ | 0 | 4 |
| AB− | 0 | 2 |
| **Total** | **30** | **53** |

La recomendación corresponde a glóbulos rojos y al escenario base, sin consumo adicional supuesto.

### Escenarios de demanda

El endpoint `POST /planificacion` permite evaluar tres escenarios.

| Escenario | Supuesto |
|---|---|
| Conservador | Sin demanda adicional |
| Esperado | Demanda semanal ingresada por el usuario |
| Elevado | 150 % de la demanda ingresada |

El paquete recibido contiene un único día de solicitudes. Por esta razón, se utiliza un modelo determinista de escenarios.

La incorporación futura de series históricas permitiría evaluar modelos estadísticos de pronóstico y medir su precisión.

---

## 11. Simulador de impacto operacional

Se implementó una funcionalidad que permite comparar los resultados obtenidos con el inventario original frente a escenarios alternativos.

El simulador reproduce las mismas solicitudes y mantiene las reglas de asignación originales.

### Escenario evaluado

¿Qué habría ocurrido si el banco de sangre hubiera comenzado el día con una unidad adicional de O negativo?

| Indicador | Escenario original | Escenario simulado |
|---|---:|---:|
| Solicitudes únicas | 35 | 35 |
| Solicitudes atendidas | 34 | 35 |
| Solicitudes rechazadas | 1 | 0 |
| Unidades asignadas | 57 | 58 |
| Nivel de atención | 97,14 % | 100 % |

El resultado muestra que, bajo las condiciones específicas del conjunto de datos entregado, una unidad adicional de O negativo habría permitido atender la totalidad de las solicitudes únicas.

Esta simulación permite evaluar decisiones de abastecimiento sin modificar el inventario operacional.

**Endpoint:** `GET /evaluacion/impacto`

### Simulación de apoyo entre establecimientos

También se incorporó un escenario hipotético para evaluar la disponibilidad potencial de apoyo desde otro establecimiento.

| Variable | Unidades |
|---|---:|
| Solicitud original | 30 |
| Stock local | 12 |
| Déficit inicial | 18 |
| Stock establecimiento externo | 20 |
| Mínimo protegido externo | 10 |
| Apoyo potencial | 10 |
| Déficit restante | 8 |

El sistema considera únicamente el excedente sobre el mínimo definido para el establecimiento externo.

La funcionalidad corresponde a una simulación de apoyo operacional. No realiza transferencias físicas, reservas distribuidas ni modificaciones de inventarios externos.

**Endpoint:** `GET /evaluacion/apoyo`

---

## 12. Pregunta de defensa del Build Day

### ¿Qué pasa con tu diseño si un hospital pide 30 unidades de O negativo de una vez y solo hay 12?

El sistema verifica la disponibilidad de unidades compatibles y vigentes dentro de una transacción.

Al detectar que existen 12 unidades disponibles para una solicitud de 30, determina un déficit de 18 unidades.

La política implementada exige que la solicitud pueda ser atendida completamente antes de confirmar la reserva.

| Concepto | Resultado |
|---|---:|
| Unidades solicitadas | 30 |
| Unidades disponibles | 12 |
| Unidades faltantes | 18 |
| Unidades reservadas | 0 |
| Stock disponible posterior | 12 |
| Respuesta HTTP | 409 Conflict |

### Justificación de la decisión

Se decidió evitar las reservas parciales automáticas para mantener una respuesta inequívoca al establecimiento solicitante y evitar la inmovilización de unidades sin una aceptación explícita.

El sistema realiza las siguientes acciones:

1. Rechaza la solicitud por disponibilidad insuficiente.
2. Informa las unidades solicitadas, disponibles y faltantes.
3. Conserva las 12 unidades disponibles.
4. Registra el resultado de la solicitud.
5. Genera una alerta crítica por déficit.
6. Evita duplicar el rechazo ante un reintento idéntico.
7. Permite evaluar alternativas de abastecimiento.

Si el establecimiento acepta recibir una cantidad menor, deberá generar una nueva solicitud con otro `request_id`.

El sistema volverá a verificar la disponibilidad antes de confirmar la reserva.

### Pruebas realizadas

| Operación | Resultado | Stock posterior |
|---|---|---:|
| Solicitar 30 unidades con R30 | Rechazo por déficit de 18 | 12 |
| Repetir R30 | Mismo rechazo sin duplicación | 12 |
| Cambiar R30 a 12 unidades | Conflicto por modificación del pedido | 12 |
| Solicitar 12 unidades con R12 | Reserva confirmada | 0 |

El escenario utiliza una base temporal con 12 unidades O− vigentes.

El archivo original del desafío dispone de 9 unidades O− utilizables después de realizar el descarte de vencimientos.

### Diferencia entre déficit y stock mínimo

En el escenario de defensa existen 12 unidades disponibles y el mínimo configurado para O− es 10.

Por esta razón, se genera una alerta crítica asociada al pedido rechazado, aunque el inventario permanezca sobre su mínimo.

Si posteriormente se reservan las 12 unidades disponibles, el stock se reduce a cero, se activa la alerta de desabastecimiento y se habilita la convocatoria de donantes elegibles.

### Evidencia

- [Prueba automatizada de defensa](test_defensa.py)
- [Resultado JSON](ejemplos/defensa.json)
- [Simulación de alertas](ejemplos/alertas.json)

```bash
python -m pytest -v test_defensa.py
```

---

## 13. Criterios de aceptación

| Criterio | Resultado esperado | Estado |
|---|---|---|
| CA1 | Selección de U-102 por vencimiento más próximo | Aprobado |
| CA2 | Selección de U-302 preservando O− | Aprobado |
| CA3 | Rechazo por incompatibilidad Rh | Aprobado |
| CA4 | Cálculo de vencimientos y alerta de plaquetas | Aprobado |
| CA5 | Idempotencia de solicitudes repetidas | Aprobado |
| CA6 | Descarte persistente de unidad vencida | Aprobado |
| CA7 | Selección de D-10 como donante elegible del caso | Aprobado |

Los escenarios se construyen utilizando el archivo original `ejemplos_aceptacion.json`.

La prueba CA7 contrasta los donantes D-10 y D-11 con el padrón completo, verificando adicionalmente la elegibilidad y el orden de convocatoria.

### Ejecución

```bash
python -m pytest -v test_banco.py
```

También pueden comprobarse directamente en:

`GET /evaluacion/criterios`

---

## 14. Pruebas de concurrencia y resiliencia

Se realizaron pruebas de presión para evaluar el comportamiento del sistema cuando múltiples solicitudes compiten por el mismo inventario.

| Clientes | Stock inicial | Identificadores | Reservas | Rechazos | Reintentos | Doble asignación |
|---:|---:|---|---:|---:|---:|---:|
| 10 | 1 | Distintos | 1 | 9 | 0 | 0 |
| 50 | 30 | Distintos | 30 | 20 | 0 | 0 |
| 100 | 1 | Distintos | 1 | 99 | 0 | 0 |
| 100 | 100 | Idénticos | 1 | 0 | 99 | 0 |

Las pruebas fueron ejecutadas sobre SQLite y PostgreSQL.

### Concurrencia mediante HTTP

Se realizó una prueba adicional utilizando dos procesos de Uvicorn.

- 50 solicitudes concurrentes.
- 9 unidades disponibles de O negativo.
- 9 unidades solicitadas por cada petición.
- 1 solicitud aceptada.
- 49 solicitudes rechazadas.
- 0 unidades disponibles al finalizar.
- 0 asignaciones duplicadas observadas.

### Pruebas adicionales

- Reversión de transacciones ante fallos.
- Persistencia después de reiniciar el servicio.
- Liberación de reservas a las 24 horas.
- Vencimiento durante una reserva.
- Intentos de transfusión de unidades descartadas.
- Solicitudes concurrentes con identificadores incompatibles.
- Reservas independientes sobre distintas filas en PostgreSQL.
- Atención simultánea de una misma alerta.
- Validación de identificadores y estructuras FHIR.

### Evidencias

- [Carga SQLite](informes/carga-sqlite.json)
- [Carga PostgreSQL](informes/carga-postgresql.json)
- [Pruebas HTTP SQLite](informes/http-sqlite.json)
- [Pruebas HTTP PostgreSQL](informes/http-postgresql.json)
- [Cobertura combinada](informes/cobertura.txt)

Los resultados corresponden a pruebas controladas del prototipo y no constituyen una certificación de rendimiento en producción.

---

## 15. Integración continua y aseguramiento de calidad

Trazario Blood incorpora integración continua mediante GitHub Actions, permitiendo verificar automáticamente la estabilidad del sistema ante modificaciones del código fuente.

El 22 de diciembre de 2026 se completó exitosamente la primera ejecución del flujo Verificar Trazario Blood sobre la rama principal del repositorio.

### Validaciones automatizadas

- Instalación de dependencias.
- Ejecución de pruebas sobre SQLite.
- Ejecución de pruebas sobre PostgreSQL.
- Pruebas de carga y concurrencia.
- Validación de cobertura mínima del 95 % en líneas y ramas.
- Construcción de contenedores Docker.
- Inicialización de servicios mediante Docker Compose.
- Verificación de disponibilidad de la API.
- Validación de los siete criterios de aceptación.
- Comprobación del escenario de defensa del Build Day.
- Validación del simulador de impacto operacional.
- Generación de evidencias de ejecución.

### Evidencia de integración continua

| Parámetro | Resultado |
|---|---|
| Plataforma | GitHub Actions |
| Flujo | Verificar Trazario Blood |
| Rama | main |
| Commit | 49afdd7 |
| Fecha | 22-12-2026 |
| Duración | 3 minutos y 7 segundos |
| Estado | Exitoso |

La ejecución en GitHub Actions permitió comprobar adicionalmente el funcionamiento de la solución en un entorno de integración independiente del entorno local de desarrollo.

[Consultar ejecuciones de GitHub Actions](https://github.com/patricioalarcon01/trazario-blood/actions)

[Consultar configuración de integración continua](.github/workflows/pruebas.yml)

---

## 16. Instalación y ejecución

### Requisitos

- Python 3.12.
- Administrador de paquetes pip.
- Docker y Docker Compose para la alternativa con PostgreSQL.

### Alternativa A. Ejecución local con SQLite

Clonar el repositorio:

```bash
git clone https://github.com/patricioalarcon01/trazario-blood.git
cd trazario-blood
```

En Windows:

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn api:app --reload
```

En Linux o macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m uvicorn api:app --reload
```

### Alternativa B. Ejecución con Docker y PostgreSQL

Desde la raíz del proyecto:

```bash
docker compose up --build -d --wait
```

Comprobar los servicios:

```bash
docker compose ps
```

Detener los servicios:

```bash
docker compose down
```

La construcción de los contenedores, el inicio de los servicios mediante Docker Compose y la comunicación de la API con PostgreSQL fueron comprobados exitosamente mediante GitHub Actions en el commit `49afdd7`.

El volumen de PostgreSQL conserva la información entre reinicios.

Las credenciales predeterminadas se destinan exclusivamente al entorno local de demostración.

### Acceso a la aplicación

| Servicio | Dirección |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| OpenAPI | http://127.0.0.1:8000/openapi.json |
| Estado del servicio | http://127.0.0.1:8000/salud |
| Evaluación de criterios | http://127.0.0.1:8000/evaluacion/criterios |
| Defensa Build Day | http://127.0.0.1:8000/evaluacion/defensa |
| Simulación de alertas | http://127.0.0.1:8000/evaluacion/alertas |
| Indicadores | http://127.0.0.1:8000/indicadores |

### Ejecución de la simulación oficial

```bash
python demo.py
```

Este procedimiento utiliza una base temporal y reproduce las solicitudes originales sin modificar la base operacional.

### Ejecución del banco de pruebas

```bash
python -m pytest -v
```

### Ejecución de pruebas de carga

```bash
python carga.py
```

### Ejecución de pruebas HTTP

```bash
python test_http_manual.py
```

Para reproducir la cobertura combinada y configurar las pruebas sobre PostgreSQL, consultar [VALIDACION.md](VALIDACION.md).

---

## 17. Principales endpoints operacionales

| Método | Endpoint | Función |
|---|---|---|
| POST | `/donaciones` | Registrar una donación |
| POST | `/solicitudes` | Solicitar y reservar glóbulos rojos |
| GET | `/unidades` | Consultar inventario |
| POST | `/unidades/{uid}/transfundir` | Confirmar una transfusión |
| POST | `/unidades/{uid}/baja` | Dar de baja una unidad |
| GET | `/alertas` | Consultar alertas |
| GET | `/alertas/bandeja` | Consultar gestión de alertas |
| GET | `/donantes/{grupo}` | Consultar donantes elegibles |
| GET | `/historial` | Consultar trazabilidad de movimientos |
| GET | `/incidentes` | Consultar incidentes por vencimiento |
| POST | `/incidentes/{uid}/investigar` | Registrar investigación |
| POST | `/incidentes/{uid}/confirmar` | Confirmar eliminación física |
| GET | `/indicadores` | Consultar indicadores de gestión |
| POST | `/planificacion` | Evaluar escenarios de abastecimiento |
| GET | `/salud` | Verificar disponibilidad del servicio |

### Ejemplo de registro de donación

```json
{
  "unidad_id": "DEMO-1",
  "grupo": "O+",
  "componente": "globulos_rojos",
  "fecha_extraccion": "2026-11-05"
}
```

El sistema calcula automáticamente el vencimiento para el 17 de diciembre de 2026.

### Ejemplo de solicitud

```json
{
  "request_id": "DEMO-R",
  "paciente_id": "PAC-1",
  "receptor_grupo": "O+",
  "cantidad": 1
}
```

Al repetir una solicitud idéntica, se comprueba la idempotencia sin generar una nueva reserva.

Los ejemplos de modificación de inventario están diseñados para una base recién inicializada. Las repeticiones de donaciones o confirmaciones ya realizadas pueden devolver HTTP 409, conforme a las reglas de negocio.

---

## 18. Datos originales del desafío

La solución utiliza directamente el paquete de datos proporcionado por la organización.

| Archivo | Utilización |
|---|---|
| `unidades.csv` | Carga inicial de inventario |
| `solicitudes.jsonl` | Procesamiento de solicitudes y reintentos |
| `establecimientos.csv` | Identificación y validación del establecimiento |
| `donantes.csv` | Elegibilidad y convocatoria |
| `umbrales.json` | Parámetros de abastecimiento y vencimiento |
| `ejemplos_aceptacion.json` | Pruebas de criterios de aceptación |
| `CODIGOS_N231.md` | Referencia de codificación administrativa |
| `codigos_n231/` | Catálogos oficiales proporcionados |
| `LEEME.txt` | Diccionario de datos y supuestos |

Los archivos originales se conservan sin modificaciones en la carpeta [datos](datos/).

Las simulaciones adicionales utilizan bases independientes y datos ficticios controlados.

---

## 19. Decisiones técnicas y supuestos

### Fecha de referencia

Se utiliza por defecto el 16 de diciembre de 2026 a las 08:00, conforme al escenario de referencia del desafío.

El reloj es configurable e inyectable para permitir pruebas reproducibles.

La configuración `RELOJ=real` permite utilizar la fecha y hora del servidor.

### Reservas importadas

Las 14 unidades reservadas del inventario original no incluyen una hora de inicio ni una solicitud asociada.

Se consideran reservadas desde el momento de la carga inicial.

Por ausencia de una solicitud vinculada, se restringe su transfusión directa.

### Persistencia

Se incorporaron dos alternativas de persistencia para facilitar la evaluación local y permitir una implementación con una base de datos compartida.

- SQLite para ejecución local y demostraciones.
- PostgreSQL para concurrencia y persistencia compartida.

Ambos motores utilizan las mismas reglas de negocio.

### Integridad de información

Las operaciones críticas se realizan mediante transacciones.

Cada cambio de estado conserva información de la unidad, momento de ejecución, estado anterior, estado posterior, motivo y solicitud relacionada cuando corresponde.

### Códigos de respuesta HTTP

| Código | Interpretación |
|---|---|
| 200 | Operación o consulta exitosa |
| 201 | Registro creado correctamente |
| 404 | Recurso inexistente |
| 409 | Conflicto o rechazo de negocio |
| 422 | Datos de entrada inválidos |
| 503 | Servicio de persistencia temporalmente no disponible |

---

## 20. Matriz de cumplimiento del desafío

| Requisito | Evidencia |
|---|---|
| R1. Vida útil | `test_CA4` |
| R2. Estados y liberación | `test_estados`, `test_24_horas` |
| R3. Compatibilidad ABO/Rh | `test_matriz`, `test_CA3` |
| R4. Priorización FEFO | `test_CA1`, `test_CA2` |
| R5. Descarte de vencimientos | `test_CA6` |
| R6. Idempotencia y concurrencia | `test_CA5`, `test_presion`, `test_reversion` |
| R7. Alertas | `test_fronteras_alerta`, `test_alertas.py` |
| R8. Convocatoria de donantes | `test_CA7`, `test_limite_donantes` |
| Registro de cambios | `/historial` |
| Solicitudes simultáneas | `test_simultaneas`, `test_reservas_independientes` |
| Recomendación semanal | `/alertas`, `/planificacion` |
| Defensa Build Day | `test_defensa.py` |
| Interoperabilidad | `test_intercambio.py` |
| Indicadores operacionales | `test_gestion.py` |
| Recuperación ante fallos | `test_robustez.py`, `test_operacion.py` |

---

## 21. Uso de inteligencia artificial

Durante el desarrollo utilicé ChatGPT y Codex como herramientas de apoyo para el análisis, diseño, implementación y verificación de la solución.

La inteligencia artificial participó en las siguientes actividades:

- Análisis del enunciado y criterios de aceptación.
- Diseño de la arquitectura y organización del código.
- Implementación de reglas de negocio.
- Generación y ejecución de pruebas automatizadas.
- Revisión de escenarios de concurrencia e idempotencia.
- Incorporación de mecanismos de interoperabilidad.
- Identificación de casos límite.
- Elaboración de documentación técnica.
- Revisión de resultados y oportunidades de mejora.

Mi participación se concentró en el análisis del problema, la definición de prioridades operacionales, la revisión funcional de la solución y la incorporación de criterios relacionados con la gestión hospitalaria y la trazabilidad.

Durante la revisión manual de la API mediante Swagger detecté dificultades en los ejemplos predeterminados de registro de donaciones. A partir de esta experiencia solicité la incorporación de ejemplos válidos y una sección independiente de evaluación que facilitara la revisión del proyecto.

También definí la necesidad de incorporar:

- Identificación explícita de unidades disponibles y faltantes.
- Registro e investigación de vencimientos.
- Gestión y escalamiento de alertas.
- Indicadores de control de gestión.
- Simulación de impacto operacional.
- Interoperabilidad mediante estándares sanitarios.
- Evidencia reproducible para los evaluadores.

Las decisiones operacionales de compatibilidad, reserva, descarte y convocatoria se ejecutan mediante reglas deterministas y verificables.

El funcionamiento de la aplicación no requiere conexión a servicios externos de inteligencia artificial.

---

## 22. Alcance y limitaciones

De acuerdo con las definiciones del desafío, se excluyen:

- Interfaz gráfica para usuarios finales.
- Autenticación y administración de perfiles.
- Compatibilidad transfusional de plaquetas y plasma.

Swagger se utiliza como herramienta de documentación y evaluación interactiva de la API.

La solución opera sobre un establecimiento ficticio y contempla simulaciones adicionales de apoyo entre instituciones.

No se realizan transfusiones reales, diagnósticos, comunicaciones clínicas externas ni transferencias físicas de hemocomponentes.

Una implementación productiva requeriría validación clínica, controles de acceso, protección de datos personales, evaluación de seguridad, homologación de integraciones y revisión de la normativa sanitaria aplicable.

---

## 23. Referencias técnicas

- [HL7 FHIR R4](https://hl7.org/fhir/R4/)
- [HL7 FHIR ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html)
- [HL7 FHIR BiologicallyDerivedProduct](https://hl7.org/fhir/R4/biologicallyderivedproduct.html)
- [HL7 FHIR Observation](https://hl7.org/fhir/R4/observation.html)
- [HL7 FHIR Bundle](https://hl7.org/fhir/R4/bundle.html)
- [GS1 Global Location Number](https://ref.gs1.org/glossary/gln)
- [ISBT 128 and Traceability](https://www.isbtweb.org/static/6627cac9-7d72-4e3b-b3bebffc43b0ac85/f405d190-5ac8-468a-b50db45aaaf55aea/TB-004-ISBT-128-and-Traceability-v110.pdf)
- [LOINC ABO and Rh Group Panel](https://loinc.org/34530-6/)
- [Catálogos de la Norma Técnica N.º 231 proporcionados por el desafío](datos/CODIGOS_N231.md)

---

## Autor

**Patricio Alarcón**

Proyecto desarrollado para el Desafío UC de Backend e Integraciones, diciembre de 2026.

**Trazario Blood — Gestión, trazabilidad e interoperabilidad de hemocomponentes.**
