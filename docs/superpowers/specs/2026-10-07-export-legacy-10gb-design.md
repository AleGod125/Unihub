# Export sintético de 10 GB para probar la migración

Fecha: 2026-10-07 · Estado: propuesto

## Objetivo

Producir un conjunto de archivos CSV de **10 GB** que simule la exportación del
sistema heredado de una universidad colombiana, con la suciedad típica de ese
tipo de exportación, para desarrollar y probar contra algo realista el pipeline
de migración de UniHub.

El archivo no es el fin: el fin es que el migrador se enfrente al volumen y a
los defectos que va a encontrar en producción.

### Éxito

- Los CSV suman 10 GB ± 1 %.
- Los datos son internamente coherentes antes de ensuciarlos: cada nota cuelga
  de una matrícula que cuelga de una sección que existe en ese período, y las
  métricas agregadas (crecimiento, retención, deserción, aprobación) dan
  resultados plausibles.
- Cada defecto inyectado queda registrado en el manifiesto, con su tipo y su
  conteo, de modo que una falla de carga se pueda atribuir al migrador o al dato.
- Generación reproducible: la misma semilla produce los mismos bytes.
- La memoria del proceso no crece con el número de estudiantes.

### Fuera de alcance

- El importador que consume estos archivos. Se construye después.
- Cargar los datos en un Postgres local: no hay disco (59 GB libres; la base
  con índices pediría 30-45 GB además de los 10 GB de CSV).
- Cambiar las tarifas que usa `seed-demo` hoy (`TUITION_2026`, promedio
  nacional). Queda como decisión aparte.

## Contexto

UniHub ya tiene un generador sintético (`backend/app/seed/generator.py`, 630
líneas) que escribe a Postgres vía SQLAlchemy, con tope de 20.000 estudiantes.
No sirve para este objetivo: construye listas de dicts en memoria antes de
insertar, y 58 millones de filas no caben.

Este trabajo agrega un **generador paralelo**, independiente de la base de
datos, que reutiliza el catálogo (`backend/app/seed/catalog.py`) y los
repertorios de nombres (`backend/app/seed/names.py`). El generador existente
no se modifica.

## El flujo que esto habilita

El rector es quien sube el archivo. Su cuenta y la universidad ya existen,
creadas por `flask unihub setup-university`. El archivo contiene **todo lo que
cuelga debajo del rector** y nada más:

    (ya existe) Universidad CUL → rector@cul.edu.co
    (en el archivo) facultades → programas → asignaturas → pénsum
                    → decanos, directores, profesores → estudiantes
                    → secciones, horarios, matrículas, notas, asistencia
                    → tarifas, cargos, pagos

Por eso el export **no incluye** la fila de la universidad ni ninguna fila del
rector (ni perfil, ni usuario, ni asignación de rol). El manifiesto solo declara
contra qué dominio institucional se carga: `cul.edu.co`.

## Decisiones

### Volumen: 10 GB por autocalibración

El peso lo domina `attendance`, que es el 87 % de las filas. Con el detalle
propuesto más abajo, cada estudiante aporta unos 248 KB a lo largo de 8 períodos
activos. La calibración real dio **71.619 estudiantes** (el promedio efectivo resultó
ser 6,3 períodos activos, no 8: las cohortes recientes quedan truncadas por la
ventana de 20 períodos).

Ese número no se fija a mano. El generador acepta `--target-size 10GB`, genera
una muestra de 200 estudiantes, mide los bytes reales por estudiante y despeja
N. Así el objetivo se cumple aunque cambie el detalle de los datos.

Conteo estimado de filas:

| Tabla | Filas reales | Peso |
|---|---:|---:|
| attendance | 62.560.033 | 8.30 GB |
| grades | 5.929.280 | 721 MB |
| enrollments | 2.087.610 | 281 MB |
| payments | 667.202 | 76 MB |
| student_period_records | 452.801 | 80 MB |
| student_charges | 417.522 | 72 MB |
| assessments | 178.320 | 19 MB |
| section_schedules | 118.880 | 12 MB |
| profiles | 74.202 | 8 MB |
| users | 74.202 | 9 MB |
| role_assignments | 74.202 | 13 MB |
| students | 71.619 | 12 MB |
| course_sections | 59.440 | 11 MB |
| professors | 2.558 |  |
| program_curriculum | 960 |  |
| subjects | 480 |  |
| tuition_fees | 400 |  |
| programs | 20 |  |
| academic_periods | 20 |  |
| faculties | 5 |  |
| **Total** | **72.769.756** | **9.58 GB** |

### Realismo del detalle académico

El catálogo actual es más delgado que un pénsum real. Se corrige, y de paso
el volumen sale solo:

| Parámetro | Hoy | Propuesto | Razón |
|---|---|---|---|
| Asignaturas por semestre | 3 | 5 | Un pénsum de 9 semestres tiene ~45 asignaturas y ~150 créditos, no 27 y 87 |
| Sesiones de asistencia | 16 (1/semana) | 32 (2/semana) | Una materia de 3 créditos se ve dos veces por semana |
| Períodos con historia | 6 | 20 (2017-1 … 2026-2) | Diez años es lo que migra una universidad de verdad |

Expandir el pénsum exige redactar unas 192 asignaturas nuevas repartidas en los
10 programas, siguiendo los planes de estudio colombianos típicos.

### Veinte programas, un pénsum por carrera

Las 10 carreras se ofrecen en jornada diurna y nocturna: 20 filas en `programs`,
con códigos `SIS-D` / `SIS-N`, que es lo que el estudiante escoge al matricularse.

El pénsum **es el mismo**. Las ~45 asignaturas de Ingeniería de Sistemas son las
mismas entidades para las dos jornadas: `subjects` está acotado a la universidad
y no se duplica. Lo que se duplica es el mapeo `program_curriculum`
(programa → asignatura → semestre), una vez por jornada.

La diferencia entre jornadas vive en el horario y en el código, en ningún otro
lado.

### Tabla nueva: horarios

El modelo actual no tiene horarios. `CourseSection` guarda asignatura, período,
programa, profesor, grupo y cupo, pero ni día ni hora. Como la diferencia entre
diurna y nocturna *es* el horario, el export incluye una tabla que hoy no existe
en `backend/app/models/academics.py`:

    section_schedules(id, section_id, weekday, starts_at, ends_at, classroom)

| Jornada | Franja | Bloques | Días |
|---|---|---|---|
| Diurna | 06:00–17:00 | 5 de 2 h | Lunes a sábado |
| Nocturna | 18:00–23:00 | 2 de 2 h + 1 de 1 h | Lunes a sábado |

Dos sesiones semanales por sección, en pares coherentes (lunes+miércoles,
martes+jueves, viernes+sábado). Ni el estudiante ni el profesor quedan con dos
clases en el mismo bloque.

Las 32 fechas de `attendance.session_date` se derivan del horario, no del azar:
una asistencia nunca cae en un día en que esa materia no se dicta.

**Consecuencia:** el migrador tendrá que crear esta tabla, o habrá que agregar
el modelo a `academics.py`. Es una ausencia real del esquema, no un capricho
del export.

### Correo personal

Se agrega la columna `correo_personal` a `profiles`. Es el canal por el que una
persona recibe sus credenciales: cuando entra al sistema todavía no tiene correo
institucional, así que el envío va al personal. Queda separada del `email`
institucional que ya vive en `users`.

La columna va **vacía para todas las filas salvo cuatro**, una por eslabón:

| Rol | Filas con correo |
|---|---|
| Decano | 1 |
| Director de programa | 1 |
| Profesor | 1 |
| Estudiante | 1 |

Las cuatro llevan `alejandroviolori@gmail.com`. El rector queda fuera a
propósito: es quien sube el archivo, no quien llega en él.

**Esas cuatro filas quedan excluidas de la capa de suciedad.** Si la corrupción
les aplicara mayúsculas, espacios sobrantes o tildes, la prueba de entrega de
credenciales fallaría sin causa visible. Van literales, y el manifiesto las
marca.

### Tarifas: promedio del Caribe

Se agrega `TUITION_CARIBBEAN_2026` a `catalog.py`, junto al `TUITION_2026` que
ya existe. El generador nuevo usa el del Caribe; `seed-demo` sigue usando el
nacional, sin cambios.

| Programa | 2026 (COP/semestre) |
|---|---|
| Ingeniería de Sistemas | 7.082.000 |
| Ingeniería Industrial | 7.681.000 |
| Ingeniería Civil | 9.405.000 |
| Medicina | 20.870.000 |
| Enfermería | 6.540.000 |
| Psicología | 7.379.000 |
| Administración de Empresas | 8.182.000 |
| Contaduría Pública | 5.017.000 |
| Derecho | 7.108.000 |
| Licenciatura en Educación Infantil | 5.692.000 |

Misma tarifa para diurna y nocturna. Los períodos anteriores se calculan
descontando 6,5 % anual desde 2026, igual que hoy.

### Datos sucios, con verdad de referencia

Los datos se generan coherentes y se ensucian **al escribir**, con tasa
configurable. Defectos previstos:

| Defecto | Dónde | Tasa |
|---|---|---|
| Fechas en tres formatos mezclados (ISO, DD/MM/AAAA, DD-MM-AA) | todas las fechas | 15 % |
| Nombres en MAYÚSCULAS | profiles | 8 % |
| Espacios sobrantes al inicio y al final | texto | 5 % |
| `N/A`, `-`, `""`, `NULL` como nulos | opcionales | 10 % |
| Cédulas duplicadas | profiles | ~200 filas |
| Decimales con coma en vez de punto | notas y montos | 12 % |
| Archivo completo en Latin-1 | uno, a elegir | 1 archivo |
| FKs huérfanas | enrollments, grades | ~500 filas |
| Correos con tildes | users | 3 % |
| Teléfonos sin formato uniforme | profiles | 20 % |

Cada uno queda contabilizado en `manifest.json`, con el conteo exacto y las
filas afectadas cuando son pocas. El manifiesto es la verdad de referencia:
conteos por tabla, checksums SHA-256 por archivo y catálogo de defectos.

## Arquitectura

### Enfoque: script standalone, streaming a CSV

Un script en `scripts/generate-legacy-export.py`, sin Flask, sin SQLAlchemy,
sin base de datos. Importa `catalog.py` y `names.py` del backend.

Se descartaron dos alternativas:

- **Generar en Postgres y exportar con `COPY TO`** sería más fiel, porque los
  datos pasarían por las restricciones reales. No cabe en disco, y cargar 58
  millones de filas por el ORM son horas.
- **Subir el tope de `seed-demo`** es lo más simple de entender e inviable en la
  práctica: acumula todo en memoria antes de insertar.

### Memoria constante

Las entidades pequeñas caben en memoria y se mantienen ahí: 6 facultades, 20
programas, 480 asignaturas, 960 filas de pénsum, 1.400 profesores, 26 decanos y
directores. Son unas 140.000 filas.

Los 71.619 estudiantes se procesan **de a uno**: se simula la trayectoria
completa del estudiante (ingreso, avance, aplazamiento, deserción o graduación),
se escriben sus filas en todos los CSV abiertos y se descarta. La memoria queda
plana, dé lo mismo si son 70.000 o 700.000.

Las secciones son la excepción: hay que conocerlas antes de matricular. Se
generan por adelantado (59.440 filas, caben) y se indexan por
(programa, período, asignatura).

### Orden de generación

    1. períodos (20)
    2. facultades (6) → programas (20)
    3. asignaturas (480) → pénsum (960)
    4. profesores (1.400) → decanos (6), directores (20)
    5. secciones (59.440) + horarios (118.880), con profesor asignado sin choques
    6. tarifas por programa y período (400)
    7. por cada estudiante: perfil, usuario, rol, matrícula académica,
       y por cada período activo: registro, matrículas, notas, asistencia,
       cargo y pagos
    8. manifiesto

Los UUID se derivan de la semilla, de modo que una segunda corrida con la misma
semilla produce los mismos identificadores.

### Salida

    data/synthetic-export/
      faculties.csv
      programs.csv
      subjects.csv
      program_curriculum.csv
      profiles.csv
      users.csv
      role_assignments.csv
      professors.csv
      students.csv
      course_sections.csv
      section_schedules.csv
      enrollments.csv
      assessments.csv
      grades.csv
      attendance.csv
      student_period_records.csv
      tuition_fees.csv
      student_charges.csv
      payments.csv
      manifest.json

`data/` se agrega a `.gitignore`.

## Verificación

El riesgo real es descubrir un defecto después de escribir 10 GB. Por eso la
validación corre **antes** de la corrida completa:

1. **Corrida de humo**: 200 estudiantes, ~15 s. Se comprueba que todas las FKs
   resuelven, que los conteos cuadran con el manifiesto, que no hay choques de
   horario y que las métricas agregadas son plausibles.
2. **Corrida sucia de humo**: los mismos 200 con la corrupción activada. Se
   comprueba que los defectos aparecen en la tasa declarada y que las cuatro
   filas con `alejandroviolori@gmail.com` salieron intactas.
3. **Calibración**: se mide bytes por estudiante y se despeja N para 10 GB.
4. **Corrida completa**: estimado 15-25 min más la escritura de 10 GB.
5. **Comprobación final**: tamaño total dentro del 1 %, checksums, y conteo de
   líneas de cada CSV contra el manifiesto.

## Lo que deberías saber

- **Medicina nocturna no existe en Colombia.** Las rotaciones clínicas lo
  impiden. Se genera igual, porque pediste las diez carreras en las dos
  jornadas, pero es la fila menos creíble del catálogo.
- **El archivo no trae universidad ni rector**, por diseño. Si el importador
  espera encontrarlos, va a fallar: la universidad se crea antes con
  `setup-university`.
- **`section_schedules` no tiene modelo en UniHub todavía.**
- **Disco**: quedan 59 GB libres. Diez caben, pero no intentes además cargarlos
  en un Postgres local sin liberar espacio.
- **UniHub no es un repositorio git**, así que esta spec no queda versionada.

## Resultado

Generado el 2026-10-07: **9.58 GB**, 72.769.756 filas, 266.1 s.
Las 16 comprobaciones de `scripts/legacy_export/validate_full.py` pasan y los 20
checksums coinciden.

Quedó un 4 % por debajo de los 10 GB: el ajuste lineal de la calibración
sobreestimó los bytes por estudiante. Para dar exactamente 10,00 GB hay que
regenerar con ~74.740 estudiantes.
