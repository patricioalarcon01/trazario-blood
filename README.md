# Trazario Blood | Desafío UC · Problema 2

Servicio de inventario para el banco de sangre ficticio del Hospital Aurora. El objetivo es asignar cada unidad una sola vez, conservar O− cuando hay alternativas y detectar pérdidas antes de calcular la disponibilidad. Las reglas son las del ejercicio académico. Uso exclusivo con datos ficticios.

**109 pruebas por motor · 99,79 % de líneas y 98,59 % de ramas en conjunto · 0 asignaciones dobles observadas.**

[Resultados y reproducción](VALIDACION.md) · [Diagramas y decisiones](ARQUITECTURA.md) · [Interoperabilidad](INTEROPERABILIDAD.md) · [Guía de Windows](WINDOWS.md)

## Guía rápida para el jurado

**Revisión sin ejecutar código.** Abrir [evidencia de la pauta](ejemplos/evaluacion.json) para comparar los siete resultados con lo esperado y revisar la defensa, la prueba simultánea y la reposición semanal. Ver también [registro de pruebas](pruebas.txt).

**Revisión interactiva.** Después de iniciar la API según las instrucciones de abajo, abrir [Swagger](http://127.0.0.1:8000/docs) y desplegar Evaluación UC. En cada GET pulsar **Try it out → Execute**. No se necesitan parámetros. Cada consulta utiliza una base temporal y puede repetirse en cualquier orden.

| Consulta | Qué comprobar |
| --- | --- |
| GET /evaluacion/criterios | CA1 a CA7, resultado esperado y obtenido. |
| GET /evaluacion/defensa | 30 solicitadas, 12 disponibles, 18 faltantes y 0 reservadas. |
| GET /evaluacion/concurrencia | Dos solicitudes simultáneas, una sola reserva y el historial de la unidad. Puede ganar cualquiera de los dos hilos. |
| GET /evaluacion/lote | 40 mensajes de la UC, 34 aceptados, 5 reintentos y 1 rechazo. Reposición por grupo para siete días. |

### Alertas para el jurado

En Swagger, desplegar **6 · Gestión de alertas** y ejecutar **GET /evaluacion/alertas** sin parámetros. Una base temporal reproduce el pedido de 30 O− con 12 disponibles. Se puede [leer el resultado guardado](ejemplos/alertas.json) sin instalar Python.

| Tiempo simulado | Acción |
| --- | --- |
| 08:00 | El pedido queda rechazado. Se abre una alerta crítica por las 18 faltantes. |
| 08:05 | TM-1 registra la atención con una nota. |
| 08:15 | La alerta sigue abierta. El sistema la deriva a coordinación dentro de la bandeja. |
| 08:20 | TM-1 documenta la comunicación y cierra la gestión. El pedido sigue rechazado y las 12 unidades permanecen disponibles. |

**Operación sobre la base activa.** GET /alertas conserva el resumen original e incorpora indicadores en gestion. GET /alertas/bandeja muestra prioridades, plazo, responsable, minutos transcurridos y bitácora. Al revisar el inventario recién cargado aparecen 29 avisos. El sistema registra un episodio por causa y referencia. Una nueva consulta no duplica una alerta activa. Si el stock se normaliza y después vuelve a bajar en otra revisión, se abre otro episodio.

| Prioridad | Condición | Plazo de resolución propuesto |
| --- | --- | ---: |
| Crítica | Stock cero o pedido rechazado por falta de unidades compatibles | 15 min |
| Alta | Vence hoy o mañana según R7, o incidente por vencimiento pendiente | 60 min |
| Preventiva | Próximo vencimiento según R7, stock bajo o riesgo de quedar bajo el mínimo en siete días | 240 min |
| Informativa | Liberación por caducidad de reserva | 1.440 min |
| Resuelta | Causa corregida o gestión del evento cerrada | Se conserva el historial |

Los plazos son supuestos operacionales editables en PLAZOS de alertas.py. La UC define R7. No establece estos tiempos de escalamiento. Al cumplirse el plazo, si la alerta sigue abierta, pasa una sola vez a coordinación. Una subida de prioridad puede adelantar el límite. La primera atención no reinicia el plazo. La revisión corre cada 60 segundos y al consultar las alertas. El reloj de demostración está fijo, por eso el ejemplo aislado adelanta la hora internamente. Las condiciones se observan al revisar, y podrían cambiar entre dos lecturas. Para rechazos, incidentes y liberaciones se usa la hora registrada del evento.

1. En **PUT /alertas/demanda** se guarda una demanda semanal hipotética por grupo. Se aplican los supuestos FEFO de planificación sin sustitución entre grupos. La alerta preventiva aparece si el escenario esperado necesita reposición. No se estima una probabilidad. Cada envío sustituye el anterior. Usar `{"demanda_semanal":{}}` para volver a cero. POST /planificacion sigue siendo independiente.
2. En **PUT /alertas/{uid}/{accion}** copiar un ID de la bandeja y elegir **atender**. El ejemplo precargado toma stock:O-:1 en una base nueva. Se guarda una identidad declarada y una nota. Solo la primera asignación se acepta. No hay autenticación en el ejercicio.
3. Para un rechazo o liberación elegir **resolver** con el mismo responsable y una nota. El cierre no cambia la reserva. Un 409 indica una transición inválida. Stock y próximos vencimientos cierran al desaparecer la causa observada. Los incidentes requieren investigación y confirmación de eliminación. Ningún cambio envía mensajes externos ni denuncias automáticas.
4. El indicador de primera atención promedia los avisos atendidos. El tiempo de resolución y el porcentaje de cumplimiento se calculan sobre los cerrados, incluidos los automáticos. Un cierre exactamente al límite cumple el plazo. Sin observaciones se devuelve null.

### Control de gestión y simulación

Estas tres consultas de Swagger incluyen valores predeterminados. Para consultar los resultados guardados, abrir [evaluación](ejemplos/evaluacion.json) e [indicadores al inicio](ejemplos/indicadores.json).

| Consulta | Pregunta | Resultado de referencia |
| --- | --- | --- |
| GET /evaluacion/impacto | ¿Qué habría cambiado con un O− adicional al abrir? | Los mismos 40 mensajes dan 35 pedidos únicos. Se pasa de 34 a 35 atendidos y de 57 a 58 unidades asignadas. |
| GET /evaluacion/apoyo | ¿Qué margen tendría otra sede con 20 O− y un mínimo de 10? | Ante el déficit de 18 podría aportar hasta 10. Aún faltarían 8. |
| GET /indicadores | ¿Cómo está la base activa? | Stock y brechas de ocho grupos, descartes por vencimiento, reservas, liberaciones y uso de O−. |

Para contrastar el resultado, cambiar extra a 0 en impacto. Ambas corridas deben coincidir. El escenario adicional usa una unidad ficticia extraída el 16 de diciembre. El ejercicio de apoyo usa cantidades hipotéticas del mismo grupo, sin reservar stock ni gestionar traslados. La decisión original de rechazar 30/12 sigue intacta. La única sede operativa es la del ejercicio.

En el lote original, 34/35 solicitudes se atendieron (97,14 %) y 57/58 unidades se asignaron (98,28 %). De las 9 asignaciones O−, 5 fueron para otros grupos. Esto describe las decisiones de compatibilidad del ejercicio. Las 9 unidades descartadas por vencimiento sobre 200 registradas equivalen al 4,50 % del lote. Esta proporción incluye vencimientos detectados al cargar y no representa una tasa anual de pérdida.

Los indicadores acumulan las respuestas originales por request_id. Una liberación posterior no borra la asignación histórica. Los reintentos no inflan el denominador y una proporción sin datos queda en null. El stock refleja el corte actual tras la limpieza de vencimientos. Las consultas aisladas nunca inyectan pedidos en esa base.

**Pruebas sobre la base activa.** Los cinco formularios operativos POST con cuerpo JSON incluyen ejemplos listos para ejecutar en una base recién inicializada. Guardan cambios. En donaciones se ejemplifica CA4 y en solicitudes se puede repetir el envío para comprobar CA5. Los dos formularios de incidentes utilizan U-1105. Repetir una donación o volver a confirmar el mismo incidente genera un conflicto 409 previsto. Para transfundir, usar los identificadores de una unidad y una solicitud realmente vinculadas.

## HL7 FHIR R4 y LOINC

La API admite solicitudes de reserva en formato ServiceRequest mediante POST /intercambio/reservas. Devuelve un Bundle con la trazabilidad de la asignación. El panel LOINC 34530-6 representa el grupo ABO (883-9) y Rh (10331-7) declarado por el solicitante. No acredita una prueba de laboratorio. La identificación opcional distingue los hemocomponentes (DIN y producto de ISBT 128) del establecimiento (GLN de GS1). No se inventan códigos para los datos recibidos.

Ver [contrato de intercambio y límites](INTEROPERABILIDAD.md), [ejemplo de entrada](ejemplos/solicitud.json) y [respuesta completa](ejemplos/reserva.json). El adaptador se limita al caso UC. La verificación del proyecto incluye 109 pruebas por motor y validación estructural con el esquema de HL7, sin certificación clínica.

## Resultado reproducible

El 16 de diciembre de 2026, 126 de las 200 unidades figuraban disponibles. La revisión descartó 9 vencidas, incluidas 4 O−. Quedaron 117 disponibles entre los tres componentes. De 40 mensajes, 35 fueron solicitudes únicas. Se aceptaron 34 y se reservaron 57 unidades distintas. Los 5 reintentos no cambiaron el inventario. REQ-0031 se rechazó a las 14:12 por falta de O−. El balance final fue de 60 disponibles, 71 reservadas (14 previas), 42 transfundidas y 27 descartadas.

Para revisar sin ejecutar, consultar [resultados.json](resultados.json) con todas las respuestas e incidentes, [pruebas.txt](pruebas.txt) con los resultados de pytest y [openapi.json](openapi.json) con el contrato HTTP. El paquete original está en datos/.

## Ejecución con PostgreSQL

Con Docker Compose v2 y el puerto 8000 libre, ejecutar desde la raíz del repositorio.

~~~sh
docker compose up --build -d --wait
docker compose ps
~~~

Verificar [motor y reloj](http://127.0.0.1:8000/salud) y abrir [Swagger](http://127.0.0.1:8000/docs). Detener con `docker compose down`. El volumen conserva los datos. La base de Compose es independiente del archivo SQLite. La contraseña predeterminada es exclusiva de la demostración local y la base no publica un puerto en el equipo anfitrión. El archivo Compose se validó con config. En Windows se incluye verificar_docker.cmd para una comprobación independiente. La construcción y el arranque quedan incluidos en el flujo de GitHub Actions, pendientes de ejecución en un entorno Docker.

También se admite una instancia PostgreSQL propia. Configurar BANCO_DB con una URI postgresql:// de una base de demostración vacía antes de ejecutar Uvicorn. El usuario requiere permisos de creación de tablas. No incluir credenciales reales en el repositorio.

## Ejecución local con SQLite

Probado con Python 3.12. Desde la carpeta descomprimida, la simulación funciona solo con la biblioteca estándar y usa una base temporal.

~~~sh
python demo.py
~~~

Para las pruebas y la API, usar un entorno virtual. En Windows se puede activar con `.venv\Scripts\activate.bat` desde cmd en lugar del comando source.

~~~sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -v
python -m uvicorn api:app
~~~

Abrir [Swagger](http://127.0.0.1:8000/docs). La primera ejecución carga inventario, sin procesar los pedidos. La API usa banco.sqlite cuando no se define BANCO_DB. Para una demostración limpia, elegir una ruta nueva en BANCO_DB antes de arrancar. La simulación no modifica esa base.

1. Consultar GET /alertas y GET /incidentes. O− tiene 9 disponibles, mínimo 10. GET /donantes/O- devuelve la convocatoria priorizada.
2. En POST /donaciones probar `{"unidad_id":"DEMO-1","grupo":"O+","componente":"globulos_rojos","fecha_extraccion":"2026-11-05"}`. Vence el 17 de diciembre.
3. En POST /solicitudes enviar dos veces `{"request_id":"DEMO-R","paciente_id":"PAC-1","receptor_grupo":"O+","cantidad":1}`. El segundo resultado indica repetida. Para verificar el estado vigente usar GET /unidades.
4. Con el ID efectivamente asignado ejecutar POST /unidades/{uid}/transfundir?request_id=DEMO-R. La solicitud debe coincidir con la reserva activa. Para una baja usar POST /unidades/{uid}/baja. Revisar GET /historial.
5. En POST /incidentes/U-1105/investigar probar `{"responsable":"TM de prueba","causa":"Ejemplo de revisión interna","medida":"Revisar rotación diaria"}`. Consultar GET /incidentes. La investigación y la eliminación se registran una vez cada una, de manera independiente.
6. Para simular la confirmación de eliminación física de una unidad vencida, usar POST /incidentes/U-1105/confirmar con `{"responsable":"TM de prueba"}`. Una segunda confirmación se rechaza.

## Arquitectura y decisiones

FastAPI y Pydantic validan las entradas en api.py. banco.py concentra reglas de negocio y persistencia.py administra transacciones en SQLite y PostgreSQL. demo.py procesa solicitudes.jsonl en orden usando la hora de cada mensaje. Los catálogos N.º 231 validan región, comuna, servicio de salud y el tipo 7 de historia clínica. El código DEIS se valida contra el hospital ficticio. La compatibilidad y la vida útil proceden del enunciado.

**Tiempo.** Por defecto el reloj está fijo el 16-12-2026 a las 08:00 para reproducir el caso. El campo fecha_hora del cliente no adelanta el reloj de la API. Para observar el paso del tiempo, iniciar con RELOJ=real y una base separada. Se usa hora local del servidor sin ajuste de huso horario. Las 14 reservas importadas carecen de hora y de solicitud asociada. Se consideran iniciadas al importar. Pueden liberarse, vencer o darse de baja. Por falta de vínculo con el pedido original, se bloquea su transfusión directa. La API revisa al iniciar, antes de cada operación y cada minuto. El modo fijo requiere cambiar de reloj para que transcurran las 24 horas. Las pruebas avanzan el reloj sin esperas.

**Estados y vencimiento (R1, R2, R5).** La fecha de extracción más 42, 5 o 365 días determina el último día utilizable de glóbulos rojos, plaquetas o plasma. Cada alta nueva empieza disponible. El historial conserva el estado inicial y los cambios con hora, causa y solicitud cuando corresponde.

| Desde | Hacia | Condición |
| --- | --- | --- |
| Disponible | Reservada | Solicitud completa |
| Reservada | Transfundida | Confirmación vigente |
| Reservada | Disponible | Han pasado al menos 24 horas y sigue vigente |
| Disponible o reservada | Descartada | Vencimiento o baja |

Transfundida y descartada son terminales. Si coinciden vencimiento y liberación, prevalece el descarte. Cada vencimiento genera un incidente interno único y queda pendiente de confirmación física. El contador de pendientes se expone en las alertas. No hay envíos externos ni certificación de eliminación real.

**Asignación (R3, R4).** Solo se reservan glóbulos rojos. Se filtran ABO y Rh, después se ordena por grupo idéntico, otros compatibles y O− como último recurso. Para un receptor O−, el grupo idéntico va primero. Dentro de cada categoría se prioriza el vencimiento más cercano (FEFO) y se desempata por ID. El mínimo activa una alerta y permite convocar donantes, sin bloquear una reserva válida.

**Consistencia (R6).** Antes de leer, SQLite adquiere BEGIN IMMEDIATE y en PostgreSQL los pedidos comparten una barrera de mantenimiento, toman un bloqueo por request_id y bloquean solo las filas elegidas para reservar. Selección, cambios, historial y resultado se confirman juntos. SQLite serializa las escrituras. En PostgreSQL dos pedidos sobre filas distintas pueden avanzar juntos. Si otra reserva gana una unidad, la selección se vuelve a calcular. request_id es clave primaria. El reintento válido recupera el resultado inicial aunque cambie la hora del mensaje. Si alguna unidad ya no pertenece a esa reserva, el POST responde 409. La API convencional distingue el resultado original y los IDs todavía activos. Los rechazos se conservan. Cambiar paciente, grupo o cantidad con el mismo ID produce conflicto. Una reserva liberada requiere una solicitud nueva. HTTP 409 señala conflicto o rechazo de negocio y 422 indica datos inválidos.

## Defensa del Build Day

**¿Qué pasa con tu diseño si un hospital pide 30 unidades de O negativo de una vez y solo hay 12?**

El hospital pide 30 unidades O−. Hay 12 disponibles y faltan 18 para completar el pedido. El sistema rechaza la solicitud (HTTP 409), reserva 0 unidades y conserva las 12 disponibles. Elegí exigir una confirmación explícita del hospital antes de aceptar un pedido menor.

El rechazo queda registrado una sola vez en las alertas del día. Como 12 supera el mínimo de 10, el sistema aún no habilita la lista de donantes. Si el hospital acepta recibir 12, debe enviar una nueva solicitud con otro identificador. Si las 12 siguen disponibles, el sistema las reserva, el stock baja a cero y se habilita la lista de donantes elegibles. Las 18 faltantes no quedan en espera automática.

### Evidencia de la prueba

Se preparó un inventario aislado de 12 unidades vigentes O−. El archivo original de la UC tiene 9 disponibles de ese grupo después de descartar las vencidas. La prueba no modifica esos datos.

| Operación | Respuesta comprobada | O− disponibles |
| --- | --- | ---: |
| Pedir 30 con R30 | HTTP 409, 12 compatibles, déficit de 18, cero reservas | 12 |
| Repetir R30 sin cambios | Mismo rechazo, sin duplicar la alerta ni alterar el historial de unidades | 12 |
| Cambiar R30 a 12 | HTTP 409 por reutilizar el ID con datos distintos | 12 |
| Pedir 12 con R12 | HTTP 200, 12 unidades distintas reservadas | 0 |

La transacción comprueba el stock y, si alcanza, asegura todas las unidades seleccionadas antes de asignarlas. Solo cambia sus estados si puede cubrir todo el pedido. La comprobación se repite al recibir R12 porque otro hospital podría haber reservado unidades entre ambas solicitudes.

El déficit de 18 corresponde a la solicitud original. La recomendación semanal calcula la reposición para mantener el mínimo. En este escenario, sin vencimientos próximos, recomienda 0 al rechazar R30 y 10 después de aceptar R12. El rechazo no genera una orden de compra ni envía mensajes a donantes.

Ejecutar `python -m pytest -v test_defensa.py` para comprobar la API convencional y la respuesta FHIR OperationOutcome. Ejecutar `python test_defensa.py` para reproducir la [evidencia JSON](ejemplos/defensa.json).

## Alertas, convocatoria y reposición (R7, R8)

El aviso incluye hoy y los tres días siguientes para glóbulos rojos y plasma, y hasta mañana para plaquetas. Se vigilan también las reservadas. El stock por grupo solo cuenta glóbulos rojos disponibles. Bajo el mínimo se listan donantes del mismo grupo sin diferimiento y con al menos 90 días desde su última donación, en orden de mayor espera. El CSV inicial carece de vínculo con las unidades. En nuevas altas se puede incluir donante_id. Se verifica la correspondencia del grupo y se actualiza la última fecha considerada en convocatorias. Si se omite, no se infiere identidad. La regla de 90 días se utiliza para convocar.

La recomendación mínima para los próximos siete días es `max(0, mínimo − disponibles + disponibles que vencen entre hoy y hoy+6)`. Se recalcula después de cada cambio al consultar las alertas. Supone que no hay nuevos consumos, entregas ni liberaciones. Un solo día de solicitudes no permite validar un pronóstico semanal. La cifra cubre el déficit y la exposición a vencimientos bajo ese supuesto.

| Grupo | Disponible inicial | Pedir al inicio | Disponible al cierre | Pedir al cierre |
| --- | ---: | ---: | ---: | ---: |
| O− | 9 | 2 | 0 | 10 |
| O+ | 30 | 0 | 19 | 6 |
| A+ | 30 | 0 | 6 | 14 |
| A− | 6 | 2 | 3 | 5 |
| B+ | 7 | 5 | 2 | 8 |
| B− | 3 | 2 | 0 | 4 |
| AB+ | 2 | 2 | 0 | 4 |
| AB− | 0 | 2 | 0 | 2 |

POST /planificacion permite probar tres escenarios modificando la demanda semanal. En el ejemplo O− parte con 9 disponibles y un mínimo de 10. Sin consumo se recomiendan 2 por el próximo vencimiento. Con demanda hipotética de 4 se recomiendan 5 y con demanda de 6 se recomiendan 7. En estos dos últimos casos se usa la unidad próxima a vencer antes de perderla. Ver [cálculo y supuestos](ARQUITECTURA.md).

## Mapa para la evaluación

| Requisito | Evidencia |
| --- | --- |
| R1 y R2 | test_CA4, test_24_horas, test_estados, test_reinicio_y_vencimiento |
| R3 y R4 | test_matriz, test_CA1, test_CA2, test_identico_primero |
| R5 y R6 | test_CA6, test_CA5, test_reversion, test_presion |
| R7 y R8 | test_fronteras_alerta, test_limite_donantes, test_CA7 |
| CA1–CA4 | test_banco.py reproduce prioridad, compatibilidad y fechas del JSON oficial |
| CA5–CA7 | test_banco.py comprueba duplicidad, descarte y convocatoria |
| Registro de cambios | GET /historial y sección cambios de resultados.json |
| Concurrencia | test_simultaneas y test_dos_pedidos_multiples usan hilos y conexiones independientes |
| Pedido semanal | GET /alertas, campo pedir para cada grupo |
| Defensa | test_build_day y test_alerta_deficit_aunque_supera_minimo |
| Intercambio | test_intercambio.py, ejemplos/ e INTEROPERABILIDAD.md |
| Gestión y paralelismo | test_gestion.py y test_operacion.py prueban la base aislada, el saldo de cada grupo, los fallos y los bloqueos |
| Seguimiento | test_revision.py cubre reintentos tras reasignación, investigación, padrón y persistencia |

Para IDs de solicitud, paciente y unidad usar de 1 a 100 caracteres alfanuméricos ASCII, admitiendo punto, guion y guion bajo después del primer carácter. El prototipo funciona en una sola sede. Las alertas se consultan dentro del servicio. No se despachan correos ni se reporta a autoridades. La validación es académica y se limita a datos ficticios.

## Verificación y uso de IA

test_banco.py utiliza ejemplos_aceptacion.json para CA1–CA7 en bases aisladas. Reconstruye la extracción cuando el ejemplo solo informa vencimiento. CA7 compara D-10 y D-11 dentro del padrón completo. También se probaron las 64 combinaciones ABO/Rh, límites de tiempo, transiciones, el lote completo y la API. Dos pruebas sincronizan hilos mediante una barrera para competir por una sola unidad con IDs distintos o iguales.

Se utilizó ChatGPT con Codex para analizar los archivos y el enunciado, proponer arquitectura y supuestos, generar el código y las pruebas, ejecutarlas, revisar resultados y redactar la documentación. La solicitud de trazabilidad de vencimientos surgió del participante. Las decisiones de reserva, descarte y convocatoria son reglas deterministas. No se entrenó un modelo ni se consulta IA durante la ejecución. El alcance excluye interfaz gráfica, autenticación y compatibilidad de plasma y plaquetas. Este prototipo no está validado para atención clínica.
