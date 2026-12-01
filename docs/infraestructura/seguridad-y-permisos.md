# Seguridad, acceso y permisos

Este documento describe cómo entra una persona a UniHub y qué puede ver o hacer una vez dentro. Todo lo que sigue se aplica en el **backend**: ocultar botones en Angular es solo comodidad; la frontera de seguridad es la API.

Código de referencia:

| Tema | Archivo |
| --- | --- |
| Correo institucional | `backend/app/services/institutional_email.py` |
| Identificar, activar, iniciar sesión | `backend/app/services/auth_service.py`, `backend/app/routes/auth.py` |
| Contraseñas y códigos | `backend/app/auth/passwords.py` |
| Sesiones y CSRF | `backend/app/auth/sessions.py` |
| Permisos por rol | `backend/app/auth/permissions.py` |
| Alcance (qué parte de la universidad) | `backend/app/auth/scope.py`, `backend/app/auth/principal.py` |
| Guardas de endpoints | `backend/app/auth/decorators.py` |
| Comandos administrativos | `backend/app/cli/__init__.py` |

## Correo institucional

### Regla

UniHub solo acepta correos de un dominio configurado como `universities.email_domain` (por ejemplo `cul.edu.co`). El rector recibe `rector@<dominio>` al configurar la institución. Las demás personas reciben un correo generado a partir de su nombre:

> **iniciales de los nombres + primer apellido completo + inicial del segundo apellido + el menor número libre**, en minúsculas y sin tildes.

| Persona | Correo |
| --- | --- |
| Alejandro Junior · Navarro · Viloria | `ajnavarrov1@cul.edu.co` |
| Ana Julia · Navarro · Vargas (la base `ajnavarrov` ya tiene el 1) | `ajnavarrov2@cul.edu.co` |
| Juan José · De la Hoz · Navarro | `jjdelahozn1@cul.edu.co` |
| María José · Muñoz · Ibáñez | `mjmunozi1@cul.edu.co` |
| Óscar · Pérez · *(sin segundo apellido)* | `operez1@cul.edu.co` |

### Algoritmo (`local_part_base` y `allocate_email`)

1. Normaliza a ASCII: quita tildes y diéresis (descomposición Unicode NFKD), pasa a minúsculas, `ñ` → `n`, y separa en palabras de letras `a-z`.
2. **Iniciales de los nombres**: primera letra de cada palabra de los nombres, ignorando partículas (`de`, `del`, `la`, `las`, `los`, `y`, `san`, `da`, `do`, `dos`, `van`, `von`).
3. **Primer apellido completo**: todas sus palabras unidas, **incluidas** las partículas (`De la Hoz` → `delahoz`).
4. **Inicial del segundo apellido**: primera letra de su primera palabra que no sea partícula (`De la Rosa` → `r`). Si no hay segundo apellido, no se agrega nada.
5. La base se recorta a 40 caracteres. Si queda vacía, error `invalid_name`.
6. **Número**: busca todos los correos existentes `<base><número>@<dominio>` y asigna el **menor entero libre** empezando en 1. Si se liberara el 2 mientras existen el 1 y el 3, la siguiente persona recibiría el 2.

### Garantías de unicidad

- `users.email` tiene restricción **única** en toda la base: es el árbitro final.
- `create_user_with_institutional_email` inserta dentro de un *savepoint*; si otra transacción concurrente ganó el mismo correo, captura el error de integridad y reintenta con el siguiente número libre (hasta 20 intentos; luego error `email_allocation_failed`, 409).
- La numeración es por dominio: `palfa1@otra.edu.co` y `palfa1@up.edu.co` pueden coexistir.
- La carga masiva de datos sintéticos (`seed-demo`) usa la misma regla, calculada en memoria (`EmailAllocator` en `seed/generator.py`).

### Validación del dominio (backend)

En cada `identify`, `activate` y `login`, antes de buscar al usuario, `university_for_email`:

1. Normaliza (recorta espacios, minúsculas) y valida el formato con `^[a-z0-9](?:[a-z0-9._-]{0,62}[a-z0-9])?@([a-z0-9-]+(?:\.[a-z0-9-]+)+)$`. Si no cumple → 422 `invalid_email`.
2. Busca una universidad con ese dominio **exacto** (los subdominios no cuentan).
3. Si no existe y el dominio es de un proveedor personal (`gmail.com`, `hotmail.com`, `outlook.com`, `yahoo.com`, `icloud.com`, `proton.me`, entre otros) → 422 `personal_email`.
4. Cualquier otro dominio desconocido → 422 `unknown_domain`.

## Primer ingreso: activación

### Por qué un código de activación

Los correos institucionales son **predecibles**: con el nombre de alguien se puede adivinar su correo. Si el primer ingreso consistiera solo en "escribe tu correo y elige contraseña", cualquiera podría apropiarse de la cuenta de otra persona antes que ella. Por eso, mientras `ACTIVATION_CODE_REQUIRED=true` (el valor por defecto), el primer ingreso exige un **código de activación** de un solo uso entregado por la institución por un canal confiable (en persona, carta, correo personal verificado…).

### Códigos

- 8 caracteres del alfabeto `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (sin `0`, `O`, `1`, `I`, `L` para que se puedan dictar o copiar a mano), presentados como `XXXX-XXXX`. Generados con `secrets` (aleatorio criptográfico).
- Al validarlos se ignoran mayúsculas, espacios y guiones: `abcd efgh` equivale a `ABCD-EFGH`.
- Se guardan solo como hash scrypt (`users.activation_code_hash`) y vencen a los `ACTIVATION_CODE_TTL_DAYS` días (30 por defecto).
- Se muestran **una sola vez**, en la salida del comando que los emite. Si se pierde, se emite otro (invalida el anterior).

### Flujo

```
Angular                     API
  │ POST /auth/identify {email}
  │ ───────────────────────►  valida dominio, busca usuario
  │ ◄───────────────────────  {"next":"activate","activationCodeRequired":true}   ← cuenta pendiente
  │                           {"next":"password"}                                 ← activa, deshabilitada o inexistente
  │
  │ POST /auth/activate {email, activationCode, password}
  │ ───────────────────────►  cuenta pendiente + no bloqueada + código vigente y correcto
  │                           + contraseña cumple la política
  │ ◄───────────────────────  200 + cookies de sesión  (la cuenta pasa a active)
  │
  │ (siguientes ingresos) POST /auth/login {email, password}
```

- `identify` no revela qué correos existen: una cuenta activa, deshabilitada o inexistente responde igual (`{"next":"password"}`). Solo las cuentas **pendientes** responden `activate`.
- Un código incorrecto o vencido cuenta como intento fallido (ver bloqueo) y devuelve siempre el mismo mensaje genérico (400 `activation_failed`).
- Una cuenta ya activa no se puede volver a activar (400 `activation_failed`).
- Con `ACTIVATION_CODE_REQUIRED=false` basta con el correo y una contraseña válida. Úsalo solo en demos controladas, nunca con personas reales.

## Contraseñas

Política (`check_password_policy`), comprobada al activar:

- mínimo **10 caracteres** (máximo 128 en la petición);
- al menos **una letra y un número**;
- no puede contener el usuario del correo (la parte antes de `@`, sin importar mayúsculas).

Si no se cumple → 422 `weak_password` con un mensaje que lista lo que falta.

Se guardan con **scrypt** (`werkzeug.security.generate_password_hash(method="scrypt")`). No hay endpoint para cambiar la contraseña ni para "olvidé mi contraseña": la recuperación se hace con `reset-access` (abajo).

## Bloqueo por intentos fallidos

- Cada contraseña o código incorrecto suma 1 a `users.failed_attempts`.
- Al llegar a `MAX_FAILED_LOGINS` (5), la cuenta queda bloqueada `LOCKOUT_MINUTES` (15) minutos (`locked_until`) y el contador vuelve a 0.
- Durante el bloqueo, `login` y `activate` responden 429 `account_locked` ("Inténtalo de nuevo en N minutos"), incluso con la contraseña correcta.
- Un ingreso correcto pone el contador en 0.
- Los errores de inicio de sesión son genéricos (401 `invalid_credentials`, "Correo o contraseña incorrectos.") y, si la cuenta no existe o no está activa, la API igual verifica un hash ficticio para que el tiempo de respuesta no delate qué correos existen.

## Sesiones

- Al activar o iniciar sesión, la API genera un token aleatorio (`secrets.token_urlsafe(32)`) y lo envía en la cookie **`unihub_session`**: `HttpOnly` (JavaScript no la puede leer), `SameSite=Lax`, `Path=/api`, `Secure` si `SESSION_COOKIE_SECURE=true`, duración `SESSION_TTL_HOURS` (12 h).
- En la base (`user_sessions`) se guarda solo el **hash SHA-256** del token, el vencimiento, la IP y el navegador. Quien obtenga una copia de la base no puede reconstruir cookies válidas.
- En cada petición (`register_session_loader`) se busca la sesión por el hash; se ignora si no existe, fue revocada, venció o el usuario no está `active`. Así, deshabilitar una cuenta corta sus sesiones de inmediato.
- La sesión dura un tiempo fijo desde el ingreso; la actividad no la extiende.
- `POST /auth/logout` marca `revoked_at` y borra las cookies.
- Como las cookies son de primer nivel con `SameSite=Lax` y la API no tiene CORS, **el frontend y la API deben servirse desde el mismo dominio** (en desarrollo, el proxy de `ng serve`; en producción, el proxy inverso).

## CSRF: doble token

- Junto con la sesión, la API crea un token CSRF, lo guarda en `user_sessions.csrf_token` y lo envía en la cookie **`unihub_csrf`** (legible por JavaScript, `Path=/`, `SameSite=Lax`, misma duración y `Secure` que la sesión).
- En toda petición `POST`, `PUT`, `PATCH` o `DELETE` que llegue con una sesión válida, el frontend debe copiar ese valor en la cabecera **`X-CSRF-Token`**. La API lo compara en tiempo constante (`hmac.compare_digest`) con el de la sesión; si falta o no coincide → 403 `csrf_failed`.
- Un sitio ajeno puede hacer que el navegador envíe la cookie de sesión, pero no puede leer `unihub_csrf` para poner la cabecera.
- Las peticiones sin sesión (`identify`, `activate`, `login`) no llevan token.

## Roles y permisos

Cinco roles (`role_assignments.role`). Los **permisos** responden "¿este rol puede usar esta función?". Están en `backend/app/auth/permissions.py`:

| Permiso | Rector | Decano | Director | Profesor | Estudiante |
| --- | :-: | :-: | :-: | :-: | :-: |
| `metrics.university` | ✓ | | | | |
| `metrics.faculty` | ✓ | ✓ | | | |
| `metrics.program` | ✓ | ✓ | ✓ | | |
| `faculties.read` | ✓ | ✓ | ✓¹ | | |
| `faculties.manage` · `deans.assign` · `programs.manage` | ✓ | | | | |
| `programs.read` · `curriculum.read` · `performance.read` | ✓ | ✓ | ✓ | | |
| `curriculum.manage` | ✓ | | ✓ | | |
| `students.read` | ✓ | ✓ | ✓ | ✓ | |
| `professors.read` | ✓ | ✓ | ✓ | | |
| `finance.read` · `finance.manage` · `people.import` · `periods.manage` | ✓ | | | | |
| `offer.read` | ✓ | ✓ | ✓ | | |
| `offer.manage` | ✓² | | ✓ | | |
| `sections.read` | ✓ | ✓ | ✓ | ✓ | |
| `teaching.manage` | | | | ✓ | |
| `ratings.read` | ✓ | ✓ | ✓ | | |
| `ratings.own` | | | | ✓ | |
| `alerts.read` | ✓ | ✓ | ✓ | ✓ | |
| `enrollment.self` · `coursework.self` · `ratings.submit` | | | | | ✓ |
| `messages.use` · `notifications.read` | ✓ | ✓ | ✓ | ✓ | ✓ |

¹ Solo para el filtro del directorio de estudiantes; su alcance no incluye ninguna facultad.
² El rector supervisa la oferta: el servicio le permite escribirla por su alcance de universidad completa.

- Solo cuentan los roles **vigentes** (`ends_on` nulo).
- Un usuario con varios roles recibe la **unión** de permisos (por ejemplo, un profesor que además es decano).
- **Las finanzas son exclusivas del rector** (`finance.read`).
- El estudiante no tiene permisos institucionales: solo sobre sus propios registros (`enrollment.self`, `coursework.self`, `ratings.submit`).
- **Escribir notas exige `teaching.manage`**, y el servicio exige además ser el profesor asignado al grupo (acceso `teach`).
- `primaryRole` en `/auth/me` es el rol de mayor jerarquía (rector > decano > director > profesor > estudiante).

## Alcance (scope)

El **alcance** responde "¿sobre qué facultades, programas, grupos o registros?". Se calcula en `Scope.from_assignments` a partir de los roles vigentes:

| Rol | Alcance |
| --- | --- |
| Rector | Toda la universidad (`whole_university`). |
| Decano | Su facultad (`faculty_ids`) y, por tanto, todos sus programas. |
| Director | Su programa (`program_ids`). |
| Profesor | Sus grupos (`Scope.teaches`) y los estudiantes inscritos en ellos (`professor_id`). |
| Estudiante | Su propio registro (`student_id`) y los grupos en que está inscrito (`Scope.enrolled_in`). |

Con varios roles, el alcance es la unión. Siempre está limitado a la universidad del usuario.

## Cómo lo aplican los endpoints

Cada endpoint con datos institucionales hace **dos** comprobaciones:

1. **Permiso**, con el decorador `@require_permission("…")`: sin sesión → 401 `unauthorized`; sin el permiso → 403 `forbidden`.
2. **Alcance**, en el servicio:
   - Recursos por id (`/metrics/faculties/<id>`, `/programs/<id>`…): `get_faculty` / `get_program` devuelven 404 `not_found` si el recurso no existe **o es de otra universidad** (no se revela su existencia) y 403 `forbidden` si es de la universidad pero está fuera del alcance.
   - Listados (`/faculties`, `/programs`, `/students`, `/performance/*`): la consulta SQL incluye el filtro del alcance (`program_filter`, `student_filter`). Los filtros de la URL (`?facultyId=`) solo **reducen** resultados; nunca amplían el alcance.

Por eso conocer una URL o un UUID nunca basta para ver datos ajenos.

Para los grupos, `services/common.get_section(principal, id, access=…)` concentra la regla: `view` (dirección del programa, decanato, rector, su profesor o un inscrito), `teach` (solo su profesor) y `manage` (dirección del programa). Archivos, mensajes y reuniones heredan el acceso del grupo: un archivo ajeno responde 403 y una conversación ajena, 404.

Más detalle (anonimato de valoraciones, política de mensajería, almacenamiento de archivos): [roles-y-operacion-academica.md](roles-y-operacion-academica.md). Las pruebas de estos casos están en `backend/tests/test_roles.py`.

### Ejemplos comprobados en `backend/tests/test_permissions.py`

- Sin sesión, `/metrics/overview`, `/finance/overview`, `/students` y `/faculties` → 401.
- Un **profesor** recibe 403 en métricas de universidad y de facultad, finanzas y facultades. En `/students` solo ve a los estudiantes de sus grupos; filtrar por otra facultad devuelve 0 resultados.
- Una **decana** (que también es profesora) ve las métricas de su facultad (200), pero recibe 403 en otra facultad, en un programa de otra facultad, en las métricas de la universidad y en finanzas. `/faculties` solo le devuelve la suya y `/students`, solo estudiantes de su facultad.
- Un **estudiante** recibe 403 en métricas, finanzas, facultades y estudiantes.
- El **rector** ve finanzas y a todos los estudiantes, crea facultades (un duplicado → 409) y nombra decanos; el profesor nombrado decano obtiene acceso a las métricas de esa facultad (la prueba lo comprueba con un nuevo inicio de sesión; en el código, roles, permisos y alcance se recalculan desde la base en cada petición, así que un cambio de rol aplica también a las sesiones ya abiertas).

En `test_auth.py`: dominios personales y desconocidos rechazados, `identify` no revela correos, activación con código, bloqueo tras 5 fallos (429), CSRF obligatorio en `logout` y `/auth/me` con roles y permisos.

## Comandos administrativos de acceso

Se ejecutan en el contenedor `api` (en producción agrega `-f compose.yaml -f compose.prod.yaml`, o define `COMPOSE_FILE`). Los códigos se muestran **una sola vez**: entrégalos por un canal seguro y no los dejes en logs compartidos.

### Configurar la institución y el rector

```bash
docker compose exec api flask unihub setup-university \
  --name "Nombre completo de la institución" \
  --short-name SIGLA \
  --domain institucion.edu.co \
  --city "Ciudad" \
  --rector-given-names "Nombres" \
  --rector-first-surname "PrimerApellido" \
  --rector-second-surname "SegundoApellido" \
  --rector-document 1234567890
```

Crea la universidad, el perfil y la cuenta `rector@institucion.edu.co` (pendiente) con rol `rector`, e imprime su código de activación. Falla si ya existe una universidad con ese dominio.

### Emitir un código de activación

```bash
docker compose exec api flask unihub issue-activation-code persona1@institucion.edu.co
```

Para cuentas **pendientes**. Reemplaza cualquier código anterior y reinicia la vigencia. Se niega si la cuenta ya está activa ("La cuenta ya está activa."; en ese caso usa `reset-access`) o si está deshabilitada ("La cuenta está deshabilitada; habilítala antes de emitir un código."). Las cuentas creadas por `seed-demo` nacen pendientes y **sin** código: usa este comando para entrar con alguna de ellas.

### Restablecer el acceso (contraseña olvidada, cuenta comprometida)

```bash
docker compose exec api flask unihub reset-access persona1@institucion.edu.co
# pide confirmación; para automatizar: --yes
```

```bash
docker compose exec api flask unihub reset-access persona1@institucion.edu.co --yes   # sin pregunta (scripts)
```

Deja la cuenta en `pending`, borra la contraseña, **revoca todas sus sesiones** y emite un código nuevo. La persona vuelve a pasar por la activación. Se niega con cuentas deshabilitadas ("La cuenta está deshabilitada; no se restablece su acceso.").

### Deshabilitar una cuenta

No hay comando; se hace en la base. Las sesiones dejan de valer en la siguiente petición:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "UPDATE users SET status = '"'"'disabled'"'"' WHERE email = '"'"'persona1@institucion.edu.co'"'"'"'
```

Ni `issue-activation-code` ni `reset-access` tocan una cuenta deshabilitada: rehabilitarla es una decisión explícita. Para hacerlo, devuélvela a `pending` y emite un código (la persona elegirá una contraseña nueva al activar):

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "UPDATE users SET status = '"'"'pending'"'"', password_hash = NULL WHERE email = '"'"'persona1@institucion.edu.co'"'"'"'
docker compose exec api flask unihub issue-activation-code persona1@institucion.edu.co
```

## Lista de verificación de seguridad en producción

- [ ] HTTPS delante de la API, `SESSION_COOKIE_SECURE=true` y `TRUSTED_PROXIES` igual al número de proxies.
- [ ] `ACTIVATION_CODE_REQUIRED=true`.
- [ ] `SECRET_KEY` y `POSTGRES_PASSWORD` nuevos y largos; `.env` con permisos `600`.
- [ ] Frontend y API en el mismo dominio.
- [ ] Base de datos sin puerto publicado (`compose.prod.yaml`).
- [ ] Nada de `seed-demo` en producción.
- [ ] Respaldos cifrados y fuera del servidor ([backups.md](backups.md)).
