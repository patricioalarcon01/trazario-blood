# Intercambio HL7 FHIR R4 · Trazario Blood

## Prueba en dos minutos

Con la API iniciada según README.md, abrir /docs o ejecutar desde la raíz (curl.exe en Windows). Enviar el archivo sin modificar para reproducir una reserva de una unidad A+ para PAC-1.

~~~sh
curl -H "Content-Type: application/fhir+json" --data-binary @ejemplos/solicitud.json http://127.0.0.1:8000/intercambio/reservas
curl http://127.0.0.1:8000/intercambio/solicitudes/DEMO-01
curl http://127.0.0.1:8000/intercambio/inventario
~~~

El primer POST devuelve un Bundle de tipo collection. Repetir el POST mantiene una sola reserva. La operación convencional POST /solicitudes comparte la clave de idempotencia. Cambiar la cantidad sin cambiar el identificador produce HTTP 409. Para probar un déficit, usar otro identificador, grupo O- y cantidad 30. Sobre la base inicial del paquete hay 9 O- utilizables y faltan 21. La defensa de 12 disponibles tiene su propia prueba aislada.

Los archivos [solicitud](ejemplos/solicitud.json), [respuesta](ejemplos/reserva.json) e [inventario tras la reserva](ejemplos/inventario.json) permiten revisar el intercambio sin servidor. El comando `python evidencia.py` los reproduce en una base independiente a partir de la solicitud. La simulación de las 40 líneas oficiales es otro escenario.

## Contrato y límites

Es un adaptador para una operación local con JSON FHIR R4 4.0.1. No implementa un servidor FHIR REST general, perfiles nacionales certificados ni transacciones FHIR. El dominio trazario.example identifica convenciones locales del ejercicio. Sus extensiones no se publican como perfiles oficiales.

| Recurso | Contenido y procedencia |
| --- | --- |
| ServiceRequest | Entrada restringida a una orden activa de glóbulos rojos. Identificador del pedido, historia clínica, centro, cantidad entera y grupo del receptor. |
| Organization | Hospital Aurora, código ficticio 999003. GLN opcional del establecimiento. |
| Patient | Identificador de historia clínica. No se inventan nombres ni características personales. |
| Observation | Panel LOINC 34530-6 con componentes ABO 883-9 y Rh 10331-7. Procede del grupo declarado en la solicitud. |
| BiologicallyDerivedProduct | Una unidad, fecha de extracción, componente, identificadores y disponibilidad. Estado exacto, vencimiento y grupo mediante extensiones locales. |
| DetectedIssue | Un incidente por vencimiento, referencia a la unidad y estado de confirmación de eliminación física. |
| OperationOutcome | Error de contrato, conflicto de reserva o solicitud inexistente. |
| Bundle | Colección de recursos con referencias internas urn:uuid estables para cada tipo e identificador. |

Un reintento de una reserva consumida, liberada o descartada devuelve HTTP 409. El GET sigue permitiendo examinar la asignación histórica.

La entrada admite exactamente la estructura del ejemplo. Cambian identificador, paciente, grupo y cantidad. Los campos adicionales se rechazan para evitar ignorar condiciones como doNotPerform. El cliente debe usar el sistema de identificación mostrado. Cuando falta stock, la respuesta explica el déficit y se puede consultar el pedido por su ID. Un error de transporte o JSON mal formado puede producir el error estándar de FastAPI.

En la salida, ServiceRequest.status queda en unknown porque el caso no provee el ciclo clínico de la orden. Las extensiones resultado-inicial y deficit-inicial informan el resultado histórico. El estado actual de cada producto puede variar por liberación, transfusión o descarte. Solo se enlaza la reserva activa correspondiente a ese pedido. En el inventario independiente se omiten referencias externas a pedidos.

### Laboratorio

Para el grupo A+ se separa A como resultado ABO y positivo como Rh. Se usa Observation.status unknown y se incluye una nota de procedencia. Los códigos LOINC identifican la observación, mientras los valores son texto. No se atribuye un análisis, fecha de examen, muestra, institución ejecutora ni resultado clínico confirmado. No se generan informes DiagnosticReport. La observación se refiere al receptor y no se deduce del grupo de la unidad compatible.

### Identificación y trazabilidad

En POST /donaciones los campos opcionales din y producto deben llegar juntos. Se admite un subconjunto alfanumérico del DIN de 13 caracteres y del código de producto de 8 caracteres, con división incluida. La combinación es única en ambos motores. El DIN puede repetirse si cambia el producto completo. La salida usa un identificador compuesto con sistema local. El código solo comprueba formato y unicidad local. No hay lectura de códigos de barras, validación de registros ICCBBA ni asignación de identificadores. Los IDs U- de la UC se conservan.

CENTRO_GLN habilita un identificador GS1 de establecimiento en Organization. Se validan 13 dígitos y el dígito verificador módulo 10. No se comprueba la titularidad. La variable queda vacía por defecto. La UC no proporciona GLN, DIN ni códigos de producto ISBT 128. Los identificadores usados en pruebas son sintéticos.

### Verificación reproducible

El archivo esquema/fhir.schema.json.zip es el [esquema oficial de HL7 R4](https://hl7.org/fhir/R4/fhir.schema.json.zip) sin modificaciones. Se utiliza localmente con JSON Schema Draft 6. evidencia.py comprueba los dos Bundle, los recursos contenidos, la unicidad de fullUrl y referencias internas. El POST valida la estructura de ServiceRequest y el contrato local. Las pruebas cubren códigos, signos, errores, idempotencia y duplicados. Estos controles no cubren todos los invariantes FHIRPath, terminología externa ni conformidad con una guía de implementación clínica.

## Referencias técnicas

- [HL7 FHIR R4 · BiologicallyDerivedProduct](https://hl7.org/fhir/R4/biologicallyderivedproduct.html), [ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html), [Observation](https://hl7.org/fhir/R4/observation.html) y [Bundle](https://hl7.org/fhir/R4/bundle.html).
- [LOINC · Panel ABO y Rh 34530-6](https://loinc.org/34530-6/).
- [ICCBBA · ISBT 128 and Traceability](https://www.isbtweb.org/static/6627cac9-7d72-4e3b-b3bebffc43b0ac85/f405d190-5ac8-468a-b50db45aaaf55aea/TB-004-ISBT-128-and-Traceability-v110.pdf).
- [GS1 · Global Location Number](https://ref.gs1.org/glossary/gln) y [distribución de productos biológicos](https://www.gs1.org/docs/gsmp/healthcare/GS1_Biologicals_Guideline.pdf).
- [Norma 231 y catálogos del ejercicio](datos/CODIGOS_N231.md).

Se comprueban también la coincidencia entre fullUrl e ID, la composición y el estado declarado del panel ABO/Rh y la coherencia entre disponibilidad y estado interno del producto. test_robustez.py incluye casos negativos de colección, referencias, duplicados y semántica local.
