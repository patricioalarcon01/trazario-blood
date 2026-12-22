# Validación reproducible

Python 3.12.16, SQLite 3.55.0 y PostgreSQL 16.2 local. Datos ficticios. La misma batería se ejecutó dos veces, en bases independientes. Los motores reciben las mismas reglas y entradas.

| Motor | Pruebas | Cobertura de líneas y ramas (métrica conjunta) |
| --- | ---: | ---: |
| [SQLite](informes/pruebas-sqlite.txt) | 109 aprobadas | [95,91 %](informes/cobertura-sqlite.txt) |
| [PostgreSQL](informes/pruebas-postgresql.txt) | 109 aprobadas | [98,64 %](informes/cobertura-postgresql.txt) |
| Unión de las ejecuciones | 109 casos distintos | [99,52 %](informes/cobertura.txt) |

Las pruebas y carga.py cubrieron entre ambos motores 962 de 964 líneas (99,79 %) y 280 de 284 ramas (98,59 %). La métrica conjunta suma 1.242 de 1.248 oportunidades (99,52 %). [Totales de cobertura](informes/metricas.json). Se excluyen los módulos de prueba y las dependencias. Los porcentajes de los motores individuales reflejan rutas distintas según el adaptador. Las dos líneas pendientes corresponden al rechazo de un catálogo territorial inválido durante la importación y a la alarma interna del ensayo de carga si los resultados son incoherentes. Se observaron dos advertencias de obsolescencia de dependencias. Los resultados no son una certificación ni una garantía de rendimiento en producción.

## Contención en el servicio de inventario

Se usó una barrera para liberar los hilos al mismo tiempo. Los casos son independientes. Se contrasta el recuento de respuestas con el historial y el saldo disponible. Los resultados funcionales fueron iguales en ambos motores.

| Clientes | Stock inicial | IDs | Reservas | Rechazos | Reintentos | Stock restante |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 10 | 1 | Distintos | 1 | 9 | 0 | 0 |
| 50 | 30 | Distintos | 30 | 20 | 0 | 0 |
| 100 | 1 | Distintos | 1 | 99 | 0 | 0 |
| 100 | 100 | Mismo | 1 | 0 | 99 | 99 |

Evidencia con p50 y p95 en milisegundos para [SQLite](informes/carga-sqlite.json) y [PostgreSQL](informes/carga-postgresql.json). Se mide desde la salida de la barrera hasta el retorno del servicio de dominio, incluida la espera de conexión. Se trata de una corrida local por escenario. Los 100 clientes no implican 100 conexiones abiertas en PostgreSQL.

## HTTP con dos procesos

Se lanzó Uvicorn con dos workers y 50 peticiones de 9 unidades O− cada una. Partiendo de 9 utilizables, una solicitud recibió HTTP 200 y 49 recibieron 409. Quedaron 0 disponibles. Informes de [SQLite](informes/http-sqlite.json) y [PostgreSQL](informes/http-postgresql.json). Es un ejercicio adicional a pytest.

## Reversión y persistencia

test_reversion provoca una excepción después de escribir el primer, segundo o tercer cambio de una reserva múltiple. Comprueba que el historial permanece idéntico, las tres unidades quedan disponibles y el mismo ID puede ejecutarse como pedido nuevo. test_reinicio_persistente reutiliza la base desde otra instancia. test_reinicio_y_vencimiento comprueba el bloqueo de una transfusión después de cambiar el reloj y reabrir la base.

## Reproducir en Linux o macOS

Para PostgreSQL usar una base de ensayo dedicada. PG_PRUEBAS debe ser una URI de PostgreSQL con permiso para crear esquemas y sin parámetro options. Cada caso crea y elimina únicamente sus esquemas aleatorios. No apuntar a datos de producción.

~~~sh
unset PG_PRUEBAS
COVERAGE_FILE=.coverage.sqlite python -m coverage run -m pytest -q
COVERAGE_FILE=.coverage.sqlite python -m coverage run --append carga.py
python test_http_manual.py

export PG_PRUEBAS='postgresql://usuario:clave@127.0.0.1:5432/ensayo'
COVERAGE_FILE=.coverage.postgresql python -m coverage run -m pytest -q
COVERAGE_FILE=.coverage.postgresql python -m coverage run --append carga.py
python test_http_manual.py
python -m coverage combine
python -m coverage report --fail-under=95
python -m coverage json
~~~

Cambiar la URI de ejemplo por una propia. BANCO_DB selecciona la persistencia de la aplicación y PG_PRUEBAS controla los ensayos. La evaluación interactiva usa SQLite temporal por diseño. Durante pytest con PG_PRUEBAS se sustituye el almacenamiento de cada escenario por un esquema PostgreSQL temporal.

## Automatización e integración continua

El proyecto incorpora un flujo de integración continua mediante GitHub Actions que permite verificar automáticamente el funcionamiento de la solución ante modificaciones del repositorio.

El flujo se ejecutó exitosamente en dos oportunidades consecutivas el 22 de diciembre de 2026 sobre la rama principal, incluyendo la construcción y ejecución de los servicios mediante Docker Compose.

### Validaciones automatizadas

- Instalación de Python y dependencias del proyecto.
- Ejecución de 109 pruebas automatizadas sobre SQLite.
- Ejecución de 109 pruebas automatizadas sobre PostgreSQL.
- Pruebas de carga, concurrencia e idempotencia.
- Pruebas HTTP mediante dos procesos independientes.
- Verificación de cobertura mínima del 95 % en líneas y ramas por separado.
- Validación de la configuración de Docker Compose.
- Construcción y ejecución de contenedores.
- Verificación de conectividad entre FastAPI y PostgreSQL.
- Comprobación de los siete criterios de aceptación.
- Validación del escenario de defensa del Build Day.
- Comprobación del simulador de impacto operacional.
- Generación de evidencias de ejecución.

### Evidencia de ejecución remota

| Ejecución | Commit | Resultado |
|---|---|---|
| Integración continua y pruebas automatizadas | 49afdd7 | Exitosa |
| Documentación técnica e interoperabilidad sanitaria | 5796144 | Exitosa |

La primera ejecución completó satisfactoriamente el proceso de validación en 3 minutos y 7 segundos.

### Resultados de validación

| Indicador | Resultado |
|---|---:|
| Pruebas aprobadas por motor | 109 |
| Pruebas fallidas | 0 |
| Cobertura combinada de líneas | 99,79 % |
| Cobertura combinada de ramas | 98,59 % |
| Cobertura conjunta de líneas y ramas | 99,52 % |
| Asignaciones duplicadas observadas | 0 |
| Validación de Docker Compose | Exitosa |
| Integración continua | Exitosa |

Los porcentajes detallados de cobertura corresponden a los informes locales incluidos en el repositorio. Las ejecuciones de GitHub Actions comprobaron adicionalmente el cumplimiento de los umbrales de cobertura establecidos y el funcionamiento de los servicios en un entorno independiente.

La validación contempla tanto la ejecución local con SQLite y PostgreSQL como la ejecución automatizada mediante contenedores en GitHub Actions.

### Evidencia técnica

- [Configuración del flujo de integración continua](.github/workflows/pruebas.yml)
- [Historial de ejecuciones de GitHub Actions](https://github.com/patricioalarcon01/trazario-blood/actions)
- [Cobertura combinada](informes/cobertura.txt)
- [Métricas de cobertura](informes/metricas.json)
- [Configuración Docker Compose](compose.yaml)
- [Dockerfile](Dockerfile)

Los resultados obtenidos respaldan la reproducibilidad y consistencia funcional del prototipo dentro del alcance académico definido por el desafío.
