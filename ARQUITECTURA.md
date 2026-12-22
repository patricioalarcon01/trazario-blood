# Trazario Blood · Decisiones de ingeniería

## 1. Componentes

```mermaid
flowchart TD
    U["Cliente o Swagger"] --> A["FastAPI"]
    A --> E["Evaluación UC"]
    E --> T["Inventarios temporales"]
    A --> F["Adaptador FHIR R4"]
    F --> B["Servicio Banco"]
    A --> B
    A --> P["Planificación semanal"]
    P --> B
    B --> R["Sesión transaccional"]
    R --> S["SQLite local"]
    R --> G["PostgreSQL"]
    D["Datos y catálogos UC"] --> B
```

La API elige un motor al arrancar. SQLite permite revisar la tarea sin servidor. PostgreSQL centraliza la persistencia para varias instancias. Los ejercicios de Evaluación UC crean bases aisladas y reproducibles. La ruta de salud identifica el motor de la aplicación activa.

## 2. Datos

```mermaid
erDiagram
    SOLICITUDES o|--o{ UNIDADES : "reserva activa"
    SOLICITUDES o|--o{ HISTORIAL : "referencia histórica"
    UNIDADES ||--|{ HISTORIAL : cambia
    UNIDADES ||--o| INCIDENTES : vence
    INCIDENTES ||--o| REVISIONES : investiga
    UNIDADES ||--o| ETIQUETAS : identifica
    UNIDADES ||--o| APORTES : vincula
    SOLICITUDES {
        string request_id PK
        string firma
        string respuesta
    }
    UNIDADES {
        string unidad_id PK
        string grupo
        string estado
        string vence
        string request_id
    }
    HISTORIAL {
        int rowid PK
        string unidad_id
        string anterior
        string nuevo
        string instante
    }
```

Modelo lógico. Las referencias entre tablas se mantienen en la aplicación. El motor impone claves únicas para las unidades, solicitudes y etiquetas. El historial se ordena por rowid interno en SQLite y secuencia única en PostgreSQL. La tabla meta evita recargar el inventario al reiniciar. Los catálogos y el padrón inicial permanecen en archivos. El alta puede registrar un aporte sin publicar los datos del donante en el intercambio del producto.

## 3. Ciclo de una unidad

```mermaid
stateDiagram-v2
    [*] --> Disponible
    Disponible --> Reservada : pedido completo
    Reservada --> Disponible : 24 horas sin uso y vigente
    Reservada --> Transfundida : coincide solicitud activa
    Disponible --> Descartada : vencimiento o baja
    Reservada --> Descartada : vencimiento o baja
    Transfundida --> [*]
    Descartada --> [*]
```

La carga inicial respeta estados preexistentes. Se evalúa primero la caducidad, después la liberación de reservas. Una unidad es válida hasta el final del día indicado por la regla académica.

## 4. Consistencia

```mermaid
flowchart TD
    I["Iniciar transacción y adquirir bloqueo"] --> V["Descartar vencidas y liberar reservas"]
    V --> K{"¿Existe el ID?"}
    K -->|Sí| R["Comparar firma y vigencia"]
    K -->|No| C["Filtrar y ordenar las unidades"]
    C --> D{"¿Alcanza el stock?"}
    D -->|Sí| A["Reservar y registrar movimientos"]
    D -->|No| N["Registrar rechazo y déficit"]
    A --> G["Guardar resultado"]
    N --> G
    G --> F["Confirmar"]
    R --> F
    A -->|Excepción| X["Revertir transacción"]
```

- SQLite mantiene BEGIN IMMEDIATE. En PostgreSQL se usa READ COMMITTED. Los pedidos toman una barrera compartida del esquema y un bloqueo asesor exclusivo por request_id. Las otras operaciones, incluidas altas y consultas de indicadores, entran en modo exclusivo. Se limitan las conexiones a 16 por proceso. Todos los escritores deben respetar el protocolo.
- La revisión bloquea las filas vencidas o caducadas que requieren limpieza. La reserva ordena las opciones según R4 y adquiere FOR UPDATE solo sobre las elegidas, en orden estable de identificador. Ese orden de bloqueo es independiente de la prioridad de asignación. Se evita SKIP LOCKED porque una fila temporalmente ocupada podría volver a quedar disponible tras una reversión.
- Si al terminar la espera quedan menos filas de las elegidas, se revierte al punto de guardado, se liberan esos bloqueos y se recalcula la prioridad. El conteo de compatibles describe la lectura de selección. El saldo puede variar por otros pedidos. Si falta stock, el rechazo se guarda y la limpieza se confirma. Un fallo durante una escritura revierte la transacción completa.
- test_reservas_independientes sincroniza dos operaciones PostgreSQL después de escribir y antes de confirmar. Si se serializaran todos los pedidos, la barrera caducaría. test_reseleccion verifica que tres pedidos de tres unidades preservan O− cuando existen nueve idénticas.
- Una excepción antes de confirmar revierte también las anotaciones del historial. El rechazo por falta de stock sí se confirma para preservar la idempotencia. Los ensayos inyectan fallos después de cada una de tres asignaciones.
- Ante indisponibilidad de la base, el cliente recibe 503 y puede reintentar con el mismo ID. El servicio no debe exponerse públicamente sin autenticación. Los ejemplos son exclusivamente académicos.

## 5. Planificación

POST /planificacion recibe cantidades semanales hipotéticas para cada grupo de glóbulos rojos. Los grupos omitidos equivalen a cero. Ejemplo reproducible en [informes/plan.json](informes/plan.json).

| Escenario | Consumo supuesto |
| --- | --- |
| Conservador | Cero, para aislar vencimientos y déficit actual |
| Esperado | Cantidad semanal indicada por quien consulta |
| Elevado | 150 % de lo indicado, redondeado hacia arriba |

El algoritmo reparte cada total mediante diferencias de consumo acumulado uniforme redondeado hacia arriba. Retira las unidades por FEFO dentro del grupo y al cierre de cada día registra solo las que vencen sin haberse consumido. Así evita sumar dos veces una unidad usada antes de vencer.

Pedido objetivo = máximo entre cero y mínimo + demanda + vencimientos sin uso − disponibles vigentes. Se excluyen reservas vigentes. Se supone reposición oportuna con vida útil mayor al horizonte, sin liberaciones, donaciones ni sustitución entre grupos. Es una estimación de volumen semanal y no garantiza el servicio día a día. El escenario conservador coincide con GET /alertas. La cifra de demanda es editable y no procede de una extrapolación estadística del único día entregado.

## 6. Persistencia de alertas

La revisión usa la transacción exclusiva del banco para consultar condiciones, recalcular el plan, sincronizar la tabla avisos y registrar cambios. La tabla demanda_alertas almacena el escenario semanal elegido. La clave primaria de avisos combina causa, referencia y episodio. Cada fila conserva el historial de esa alerta en JSON. La revisión lee el conjunto completo, adecuado al volumen del desafío. Cambiar de instancia no borra la bandeja si se conserva la misma base.

La detección de stock y vencimiento se realiza por muestreo. La vigencia de una unidad y el cumplimiento de la reserva se verifican en el motor de inventario aunque la bandeja todavía no se haya consultado. El escalamiento se registra al detectar el plazo cumplido. La marca histórica permanece al cerrar la gestión, pero el destino pasa a archivo.
