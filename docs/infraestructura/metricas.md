# Métricas

Definiciones exactas de los indicadores que calcula la API. Las académicas están en `backend/app/services/metrics_service.py`; las de desempeño por persona en `performance_service.py`; las financieras en `finance_service.py`. Las métricas son herramientas de apoyo para la institución, nunca decisiones automáticas sobre estudiantes.

## Conceptos

- **Unidad**: la parte de la universidad que se mide: toda la universidad, una facultad o un programa (`Unit`). Una fila pertenece a la unidad según su **programa** (`program_id`): para el historial de estudiantes, el programa que tenía el estudiante **en ese período** (`student_period_records.program_id`); para notas y asistencia, el programa del grupo (`course_sections.program_id`).
- **Período**: el que llega en `?period=AAAA-T`, o el vigente (`is_current`) si no se envía.
- **Período anterior**: el de la misma universidad con la fecha de inicio inmediatamente anterior. Si no existe, las comparaciones y la deserción quedan en `null`.
- **Evolución**: la misma métrica en los últimos 6 períodos hasta el seleccionado (incluido), en orden cronológico.

## Indicadores académicos

| Indicador (campo) | Definición | Fuente |
| --- | --- | --- |
| **Estudiantes** (`students`) | Número de registros del período con estado `activo` **o** `graduado`. Se incluyen los graduados porque estudiaron ese período y se graduaron al final de él. No cuentan `retirado` ni `aplazado`. | `student_period_records` |
| **Nuevos** (`newStudents`) | Registros del período con `is_new = true` (primer período del estudiante), cualquiera sea su estado. | `student_period_records` |
| **Graduados** (`graduates`) | Registros del período con estado `graduado`. | `student_period_records` |
| **Profesores** (`professors`) | Profesores distintos que tienen al menos un grupo del período en la unidad. | `course_sections` |
| **Crecimiento** (`students.change`) | `(estudiantes del período − estudiantes del período anterior) / estudiantes del período anterior × 100`, redondeado a 1 decimal. | |
| **Deserción** (`desertionRate`) | Base: estudiantes con estado `activo` en el **período anterior** dentro de la unidad (los `graduado` no entran: terminaron, no desertaron). Desertores: los de la base que en el período actual **no** tienen un registro `activo`, `graduado` o `aplazado` (en cualquier programa, así que un cambio de programa no cuenta como deserción). Tasa = desertores / base. `null` si no hay período anterior o la base es 0. | `student_period_records` |
| **Retención** (`retentionRate`) | `1 − deserción`. | |
| **Rendimiento** (`averageGrade`) | Para cada inscripción `inscrito` en grupos del período y la unidad: nota ponderada **hasta ahora** = `Σ(nota × peso) / Σ(peso)` de las evaluaciones ya calificadas. Luego, promedio simple de esas notas entre inscripciones. Las inscripciones sin ninguna nota no cuentan. Escala 0–5. | `enrollments`, `grades`, `assessments` |
| **Aprobación** (`approvalRate`) | Proporción de esas mismas inscripciones con nota ponderada **≥ 3,0**. | ídem |
| **Asistencia** (`attendanceRate`) | Proporción de marcas de asistencia del período y la unidad con estado `presente` o `tarde`. `ausente` y `justificada` cuentan como no asistencia. | `attendance` |
| **Facultades / programas** (`faculties`, `programs`) | Número de facultades y programas **activos** de la unidad (sin comparación). | `faculties`, `programs` |

Notas:

- **Períodos en curso**: como el rendimiento y la aprobación se calculan con las evaluaciones calificadas *hasta la fecha*, en un período en curso reflejan notas parciales (por ejemplo, solo el primer corte) y pueden cambiar bastante al cerrar. La asistencia también es parcial. La respuesta incluye `isCurrentPeriod` para que la interfaz lo indique.
- La nota ponderada no usa `enrollments.final_grade` (que solo existe al cerrar el período), por eso funciona igual en períodos cerrados y en curso. En un período cerrado con todas las evaluaciones calificadas, coincide con la nota final.
- La deserción mide el paso de un período al siguiente (deserción por período), no la deserción por cohorte.

## Comparaciones: porcentaje vs. puntos porcentuales

Cada indicador se devuelve como `{"value", "previous", "change", "changeKind"}`:

| `changeKind` | Se usa en | `value` / `previous` | `change` |
| --- | --- | --- | --- |
| `percent` | Conteos: estudiantes, nuevos, graduados, profesores; montos financieros | Número | **Variación porcentual**: `(actual − anterior) / anterior × 100`, 1 decimal. `null` si el anterior es 0 o no existe. |
| `points` | Tasas: aprobación, asistencia, deserción, retención, recaudo | Porcentaje con 1 decimal (p. ej. `4.4` = 4,4 %) | **Diferencia en puntos porcentuales**: `actual − anterior`. Pasar de 4,0 % a 4,4 % es `+0.4` puntos, no `+10 %`. |
| `absolute` | Rendimiento | Nota con 2 decimales | Diferencia en la escala de notas (`3.42 − 3.38 = 0.04`). |

Las tasas se comparan en puntos porcentuales a propósito: decir que la deserción "creció 10 %" cuando pasó de 4,0 % a 4,4 % exagera el cambio.

Ejemplo real (datos sintéticos de la CUL, período 2026-2 frente a 2026-1): estudiantes `285` frente a `269` → crecimiento `+5.9` %. De los 250 estudiantes `activo` en 2026-1, 11 no continuaron → deserción `4.4` (puntos de porcentaje), retención `95.6`.

## Formas de respuesta

- `GET /metrics/overview`, `/metrics/faculties/<id>`, `/metrics/programs/<id>`: todos los indicadores con comparación (`overview`) y `evolution`, una lista con `period`, `students`, `averageGrade` (2 decimales) y `approvalRate`, `desertionRate`, `attendanceRate` en porcentaje con 1 decimal.
- Tablas de facultades, programas, decanos y directores (`compact`): `students` con comparación, y `averageGrade`, `approvalRate`, `attendanceRate`, `desertionRate` del período sin comparación (porcentajes con 1 decimal).

Ver [api.md](api.md) para las formas completas.

## Desempeño por persona (`/performance/*`)

- **Decanos**: indicadores `compact` de la facultad que dirigen (decanos vigentes).
- **Directores**: indicadores `compact` de su programa (directores vigentes).
- **Profesores**: una fila por profesor con grupos en el período, dentro del alcance de quien consulta:
  - `sections`: grupos distintos que dicta; `students`: estudiantes distintos inscritos en ellos (cualquier estado de inscripción);
  - `averageGrade` y `approvalRate`: mismas reglas que arriba (inscripciones `inscrito`, nota ponderada hasta ahora, aprobación ≥ 3,0) sobre sus grupos;
  - `attendanceRate`: `presente` + `tarde` sobre las marcas de sus grupos.
  - Ordenados por rendimiento descendente.

Estas cifras describen a los grupos que la persona tuvo a cargo; no son una evaluación de desempeño laboral.

## Métricas financieras (`/finance/overview`, solo rector)

Se calculan sobre `student_charges` del período. Cada cobro se atribuye al programa en el que estaba el estudiante **en ese período** (`student_period_records`, unido por estudiante y período), igual que las métricas académicas; así, si un estudiante cambia de programa, sus cobros anteriores siguen contando en el programa donde se generaron. Un cobro sin registro del estudiante en ese período no se cuenta.

| Indicador | Definición |
| --- | --- |
| `gross` | Suma de `gross_amount` (valor antes de descuentos). |
| `discounts` | Suma de `discount_amount` (becas y descuentos). |
| **Facturado** (`billed`) | Suma de `net_amount` = bruto − descuentos. |
| **Recaudado** (`collected`) | Suma de todos los pagos (`payments`) registrados contra esos cobros, sin importar la fecha de pago. |
| **Cartera / saldo pendiente** (`outstanding`) | `facturado − recaudado`. |
| **Tasa de recaudo** (`collectionRate`) | `recaudado / facturado × 100`, 1 decimal; `null` si no hay facturación. Se compara en puntos porcentuales. |
| `studentsBilled` | Número de **estudiantes distintos** con cobro en el período. |
| `tuition` (por programa) | Valor de la matrícula del programa en el período (`tuition_fees`). |

- Montos en COP, redondeados a pesos enteros. `billed`, `collected`, `outstanding` y `discounts` se comparan con el período anterior en **porcentaje** (`changeKind: percent`).
- Desgloses `byFaculty` y `byProgram` con las mismas cifras más `charges` (cobros) y `students` (estudiantes distintos), agrupados por el programa del período.
- `evolution`: facturado, recaudado y tasa de recaudo de los últimos 6 períodos.
- **Período en curso**: el recaudo es parcial porque los pagos siguen llegando; una tasa de recaudo baja en el período vigente no indica por sí sola un problema. En los datos sintéticos, 2026-2 tiene un recaudo de alrededor del 86 % mientras que los períodos cerrados están entre el 93 % y el 98 %.
- UniHub registra cobros y pagos, no los procesa: no hay pasarela de pagos.
