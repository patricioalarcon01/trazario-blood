# Abrir Trazario Blood en Windows

Descomprime el proyecto en una carpeta nueva. En el Explorador entra en la carpeta donde aparece api.py, escribe cmd en la barra de direcciones y presiona Enter. Si otra versión está activa en el puerto 8000, detén su servidor con Ctrl + C.

## Inicio con Python 3.12 y SQLite

~~~bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
set BANCO_DB=banco.sqlite
set PG_PRUEBAS=
python -m pytest -q
python -m uvicorn api:app
~~~

Abrir [Swagger](http://127.0.0.1:8000/docs). En Evaluación UC pulsar Try it out y Execute. Los cuatro escenarios se pueden repetir. El apartado de planificación acepta una demanda hipotética. GET /salud muestra el motor de la base activa.

## Alternativa con Docker Desktop y PostgreSQL

Con Docker Desktop iniciado y el puerto 8000 libre, ejecutar en la carpeta del proyecto.

~~~bat
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
~~~

Abrir [salud](http://127.0.0.1:8000/salud) y comprobar que indica PostgreSQL. Para revisar el arranque usar `docker compose logs api db`. Para ejecutar las pruebas en esquemas aislados dentro del servicio, sin publicar el puerto de la base, usar el siguiente comando en CMD.

~~~bat
docker compose exec api sh -c "PG_PRUEBAS=$BANCO_DB python -m pytest -q"
docker compose down
~~~

La API utiliza el usuario y contraseña de demostración de compose.yaml. El volumen local se conserva al detener los servicios. No mezclar con una instalación clínica.

## Actualizar GitHub

Usa la carpeta nueva y limpia antes de crear el entorno virtual. Sube el contenido a la raíz del repositorio. Incluye los archivos cuyo nombre comienza con punto, sobre todo .coveragerc y .github/workflows/pruebas.yml. Verifica que GitHub muestre el flujo en Actions. Si usas Git, revisa git status antes de confirmar. El archivo del formulario se entrega por separado.

## Verificación independiente de Docker

Con Docker Desktop en modo Linux abierto, en CMD ejecutar `verificar_docker.cmd`. Requiere el puerto 18080 libre. Usa un proyecto temporal con nombre aleatorio y un volumen independiente. Comprueba el motor, los siete criterios, el déficit de 18 y la simulación de impacto. Comprueba además que las simulaciones no añadieron solicitudes a la base activa. Al terminar intenta eliminar los contenedores y el volumen de ese proyecto temporal. El comando devuelve 0 si todas las comprobaciones pasan. El script no se ha ejecutado en Windows en el entorno de preparación.

Para ejecutar el flujo en GitHub, comprobar que el repositorio contiene `.github/workflows/pruebas.yml` y `.coveragerc` en la raíz correspondiente. En Actions, elegir **Verificar Trazario Blood** y revisar la ejecución del commit entregado. El archivo README.md debe aparecer al abrir el repositorio.
