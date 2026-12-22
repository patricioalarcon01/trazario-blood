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

## Automatización

El [flujo de integración](.github/workflows/pruebas.yml) prepara ambos motores, verifica cobertura combinada, ejecuta la carga y realiza una comprobación de Compose. Se validó la sintaxis del flujo con actionlint 1.7.7 y se ejecutó docker-compose config con Compose 2.26.1. Docker Compose no pudo iniciar los contenedores porque el entorno denegó la conexión al motor. GitHub Actions quedó pendiente de ejecución remota. El flujo exige al menos 95 % por separado en líneas y ramas, ejecuta pruebas HTTP en ambos motores y verifica el arranque de los contenedores. Los resultados de PostgreSQL provienen de un servidor local real iniciado fuera de Docker.
