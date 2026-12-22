@echo off
setlocal
cd /d "%~dp0"
set "PRUEBA=uc-verificacion-%RANDOM%-%RANDOM%"
set "PUERTO_UC=18080"
docker compose -p %PRUEBA% config --quiet || goto error
docker compose -p %PRUEBA% up --build -d --wait --wait-timeout 180 || goto error
docker compose -p %PRUEBA% exec -T api python -c "import json,urllib.request as u; get=lambda path: json.load(u.urlopen('http://127.0.0.1:8000/'+path,timeout=30)); assert get('salud')['motor']=='PostgreSQL'; assert get('evaluacion/criterios')['aprobados']==7; assert get('evaluacion/defensa')['faltan']==18; assert get('evaluacion/impacto')['rechazos_evitados_netos']==1; assert get('indicadores')['pedidos_unicos']==0" || goto error
docker compose -p %PRUEBA% down --volumes || exit /b 1
echo Verificacion Docker correcta.
exit /b 0
:error
echo Fallo de Docker. Proyecto temporal %PRUEBA%.
docker compose -p %PRUEBA% ps -a
docker compose -p %PRUEBA% down --volumes
exit /b 1
