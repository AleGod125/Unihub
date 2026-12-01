# Roles y operación académica

UniHub tiene cinco espacios de trabajo sobre **una sola base de datos y un solo modelo de permisos**. Ningún espacio es una aplicación aparte: comparten API, componentes, navegación y sistema visual, y cada uno ve lo que su rol y su alcance le permiten.

| Rol | Espacio | Alcance (lo que puede ver) | Lo que hace |
| --- | --- | --- | --- |
| Rector | `/rectoria` | Universidad completa | Métricas institucionales, facultades, programas, decanos, finanzas globales (exclusivas), carga masiva, **períodos y apertura de matrícula**, alertas, mensajes y anuncios. |
| Decano | `/decanato` | Su facultad | Indicadores de la facultad y de cada programa, directores, profesores (carga y valoración), estudiantes (ficha completa), alertas, anuncios a la facultad y mensajes. |
| Director de programa | `/direccion` | Su programa | Indicadores del programa, **oferta académica** (grupos, profesores, cupos, modalidad, franjas, publicación), pénsum, profesores, estudiantes, alertas y mensajes. |
| Profesor | `/docencia` | Sus grupos | Próximas clases, horario, grupos, libro de notas con auditoría, asistencia por sesión, actividades y entregas, reuniones, canal del grupo, alertas de sus estudiantes. |
| Estudiante | `/estudiante` | Sus propios registros | Inicio con horario semanal, **matrícula**, espacio por asignatura (actividades, entregas, notas publicadas, asistencia, reuniones), historial y mapa del pénsum, valoración anónima de profesores y mensajes. |

Una persona con varios roles (un profesor que además es decano) ve el enlace **Cambiar de espacio** en la barra lateral. La ruta antigua `/espacio` redirige al espacio principal de cada persona.

## Cómo se aplican los permisos

La seguridad está en el backend; ocultar un botón en Angular nunca es la barrera.

1. **Permiso del rol** (`backend/app/auth/permissions.py`): ¿este rol puede usar esta función? Por ejemplo `offer.manage` (solo director, y el rector que lo supervisa), `teaching.manage` (profesor), `enrollment.self` (estudiante), `finance.read` (solo rector).
2. **Alcance sobre el recurso** (`backend/app/auth/scope.py`): ¿este usuario tiene relación con *este* grupo, programa, estudiante o archivo? Las funciones `Scope.teaches`, `Scope.enrolled_in`, `Scope.manages_program_id`, `Scope.can_view_section`, `Scope.section_filter` y `Scope.student_filter` se usan en cada servicio.
3. **Nivel de acceso a un grupo** (`services/common.get_section`): `view` (rector, decano o director del programa, su profesor o un estudiante inscrito), `teach` (solo el profesor asignado) y `manage` (dirección del programa).

Consecuencias concretas, todas cubiertas por pruebas:

- Un profesor no puede leer ni escribir en un grupo de otro profesor aunque cambie el identificador en la URL (403).
- Un decano no ve estudiantes, profesores ni programas de otra facultad (404 en reportes, 403 en métricas).
- Un estudiante no puede ver la lista de su grupo, el libro de notas, las entregas de sus compañeros ni descargar sus archivos (403).
- Un estudiante nunca puede escribir notas: el endpoint exige `teaching.manage`.
- Las finanzas globales siguen siendo exclusivas del rector.

## Oferta académica y horarios (dirección del programa)

Una **asignatura** es parte del pénsum; un **grupo** (`course_sections`) es una oferta de esa asignatura en un período, con su profesor, cupo, modalidad y franjas semanales (`section_meetings`). Una asignatura puede tener varios grupos con horarios y profesores distintos.

- El director crea grupos en **borrador** solo para asignaturas del pénsum de su programa y para períodos que no han terminado.
- Al crear, editar o publicar, el servidor rechaza (409) dos clases simultáneas del mismo **profesor** en el período y dos grupos simultáneos en la misma **aula**. La respuesta explica cada choque.
- Publicar exige profesor y al menos una franja. Solo los grupos **publicados** aparecen en la matrícula.
- Cambiar el horario de un grupo publicado con estudiantes inscritos les envía una notificación. El cupo nunca puede bajar de los inscritos.
- La vista **Horario de cohorte** muestra cómo encajan los grupos de un mismo semestre.

## Matrícula

El rector abre la matrícula de un período en **Períodos y matrícula** (solo un período a la vez; nunca uno terminado). Entonces:

1. El estudiante ve los grupos publicados de su programa, sin las asignaturas que ya aprobó ni las que está cursando. Por defecto se muestran las de su semestre y el siguiente; puede ver todo el pénsum.
2. Al elegir grupos, la vista previa del horario se actualiza al instante y marca los choques, los grupos sin cupo y las asignaturas duplicadas. Pasar el cursor sobre un grupo lo muestra rayado en el horario antes de elegirlo.
3. **Matricular** confirma todo en **una transacción**: bloquea la fila del estudiante y las filas de los grupos elegidos (`SELECT … FOR UPDATE`, en orden fijo para que dos estudiantes nunca se bloqueen entre sí), vuelve a contar cupos bajo el bloqueo y valida de nuevo toda la selección. O se crean todas las inscripciones o ninguna.
4. Se registra el `student_period_records` del período, un evento de auditoría y una notificación.

Una prueba lanza dos matrículas **simultáneas** por el último cupo: una recibe 201 y la otra 409, y queda exactamente una inscripción.

Los prerrequisitos y reglas de promoción no están configurados en el modelo todavía; por eso no se inventan. Para ajustar una matrícula ya confirmada, el estudiante debe acudir a la dirección del programa (flujo formal pendiente).

## Docencia

- **Evaluaciones y notas.** Escala institucional 0,0–5,0. La suma de ponderaciones de un grupo no puede superar el 100 %. Toda modificación de una nota ya registrada deja una fila en `grade_changes` (antes, después, quién, cuándo y motivo); la interfaz pide el motivo. Los estudiantes solo ven una evaluación cuando el profesor la **publica**.
- **Asistencia.** Pertenece a una **sesión de clase** (`class_sessions`, única por grupo y fecha). Estados: presente, tardanza, justificada y ausente. No se duplica: registrar dos veces la misma fecha reutiliza la sesión. No se registra asistencia de clases futuras.
- **Actividades y entregas.** Tarea, proyecto o material; con instrucciones, adjuntos, publicación, fecha límite y nota máxima. El estudiante entrega texto, archivos o ambos; puede reemplazar su entrega hasta que la revisen. Las entregas fuera de plazo se marcan. El profesor califica y deja retroalimentación.
- **Reuniones.** Presenciales (con lugar) o con enlace que el profesor aporta. La videollamada **integrada** está modelada (`mode = 'integrada'`) pero **no configurada**: la API la rechaza con un mensaje claro y la interfaz la muestra deshabilitada. Ver «Integraciones pendientes».

## Archivos

- Se guardan fuera de cualquier carpeta pública, en `UPLOAD_ROOT` (por defecto `backend/instance/uploads/<universidad>/<aleatorio>`), con nombre aleatorio; la base guarda solo esa clave, el nombre original, el tipo, el tamaño y el SHA-256.
- Tipos permitidos: documentos de Office y OpenDocument, PDF, texto, CSV, imágenes, ZIP y algunos formatos de código. Tamaño máximo por archivo: `universities.max_upload_mb` (20 MB por defecto). Hasta 10 archivos por envío.
- Cada descarga pasa por `GET /files/<id>`, que autoriza: los adjuntos de una actividad, a quien puede ver el grupo; los de una entrega, solo a su autor y al profesor del grupo.

## Valoración de profesores

- Escala de 1 a 5 estrellas. Un estudiante puede valorar a un profesor que le dio clase en un período **ya terminado** (ventana de un año) y solo una vez por profesor y período.
- **Anonimato por diseño:** `professor_ratings` guarda solo profesor, período y estrellas — sin estudiante y sin hora. `rating_receipts` guarda que el estudiante ya valoró (para impedir duplicados y verificar elegibilidad) sin ninguna relación con la valoración. Ambas filas se escriben en la misma transacción.
- El promedio solo se muestra cuando hay al menos `universities.rating_min_responses` respuestas (5 por defecto); por debajo se indica «Sin información suficiente». Ve las valoraciones el propio profesor (agregadas), la dirección de su programa, su decanatura y el rector.
- No se generan valoraciones sintéticas. Las pantallas recuerdan que la valoración es percepción estudiantil, no una medida absoluta.

## Alertas académicas

`services/alert_service.py` calcula, para el período, señales explicables por estudiante. Cada señal trae el valor medido y el umbral de la universidad:

| Señal | Umbral (columna en `universities`) |
| --- | --- |
| Asistencia baja (con al menos 3 registros) | `alert_attendance_below` (80 %) |
| Varias asignaturas por debajo de la nota aprobatoria | `alert_failing_subjects` (2) y `passing_grade` (3,0) |
| Actividades vencidas sin entregar | `alert_missing_submissions` (3) |
| Descenso frente al promedio del período anterior | `alert_grade_drop` (0,5) |

Las alertas priorizan acompañamiento. **No predicen deserción ni ejecutan decisiones**: no cambian estados ni bloquean nada. Cada rol las ve en su alcance (el profesor, solo con los datos de sus grupos).

## Comunicación

- **Conversaciones privadas** entre personas con relación académica. La política está en `COMMUNICATION_POLICY` (`services/messaging_service.py`): por ejemplo, un estudiante puede escribir a sus profesores, al director de su programa y al decano de su facultad, pero no al rector; el decano puede escribir al rector y a otros decanos. Una vez abierta la conversación, sus miembros pueden responder. Es configurable por institución editando esa tabla.
- **Canal del grupo**: conversación del profesor con sus estudiantes inscritos; la membresía se sincroniza con la lista del grupo.
- **Anuncios institucionales**: el rector a toda la universidad; el decano a su facultad.
- Toda lectura y escritura verifica que el usuario sea miembro. Una conversación ajena responde 404 (no se revela su existencia).
- Los mensajes se actualizan por sondeo cada 8 segundos mientras la pestaña está visible.

## Notificaciones

En la aplicación (campana de la barra superior): nuevos mensajes privados, actividades publicadas, notas publicadas, cambios de horario, reuniones, entregas revisadas, asignaciones de grupo, matrícula confirmada y anuncios. `services/common.notify` es el único punto de envío: ahí se conectará el correo electrónico o las notificaciones push cuando se configuren.

## Auditoría

`audit_events` registra operaciones sensibles con actor, acción, entidad y detalles: grupos creados, editados, publicados y eliminados; matrícula confirmada; notas publicadas; períodos creados y matrícula abierta o cerrada. Los cambios de nota tienen además su propio historial (`grade_changes`). Las valoraciones **no** se auditan con el actor, para preservar el anonimato.

## Historial entre períodos

Cambiar de período no borra nada: inscripciones, notas, asistencia, entregas y valoraciones se conservan. El espacio activo del estudiante y del profesor muestra el período **en curso**; el historial académico del estudiante y los reportes de la dirección muestran todos los anteriores.

## Integraciones pendientes (interfaces identificadas, no simuladas)

| Integración | Dónde se conecta | Estado |
| --- | --- | --- |
| Videollamada integrada | `Meeting.mode = 'integrada'`, `teaching_service.create_meeting` | Rechazada con mensaje explícito hasta configurar un proveedor. |
| Correo y notificaciones push | `services/common.notify` | Solo notificaciones en la aplicación. |
| Mensajería en tiempo real | `routes/communication.py` | Sondeo; se puede sustituir por WebSocket sin cambiar las tablas. |
| Solicitudes formales (p. ej. ajustes de matrícula, trámites financieros) | — | Por diseñar; el chat no reemplaza un trámite formal. |
| Prerrequisitos y reglas de promoción | `enrollment_service._problems` | No configurados en el modelo; no se inventan. |

## Cuentas de prueba

Los datos sintéticos (`seed-demo`) crean todas las personas en estado pendiente. Para entrar con cualquiera:

```bash
docker compose run --rm -e RUN_MIGRATIONS=false api flask unihub issue-activation-code correo@cul.edu.co
```

y en `/acceso` se usa el código para elegir contraseña.
