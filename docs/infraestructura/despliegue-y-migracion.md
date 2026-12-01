# Despliegue y migración a otro servidor

Guía paso a paso para instalar UniHub en un servidor nuevo (propio o en la nube) o mudarlo desde otro. Supone un servidor Linux (por ejemplo Ubuntu 24.04 LTS) con acceso por SSH y un dominio, por ejemplo `unihub.institucion.edu.co`, apuntando a su IP.

## Arquitectura en producción

```
Internet ──HTTPS:443──► Proxy inverso en el anfitrión (Caddy o Nginx)
                          ├─ /api/*  ──► 127.0.0.1:5180 ──► contenedor api (gunicorn, 3 workers, :5000)
                          │                                     └─► contenedor db (PostgreSQL 17, sin puerto publicado)
                          └─ /*      ──► archivos estáticos de Angular (frontend/dist/frontend/browser)
```

- Frontend y API **deben** compartir dominio: la app llama a `/api/v1` con ruta relativa, las cookies de sesión son `SameSite=Lax` y la API no tiene CORS.
- La API y la base solo escuchan en `127.0.0.1`; lo único expuesto a Internet es el proxy (80/443).
- `compose.prod.yaml`: `UNIHUB_ENV=production`, gunicorn, sin código montado, base sin publicar.

## 1. Preparar el servidor

Recursos orientativos para empezar: 2 vCPU, 4 GB de RAM y 40 GB de disco (los datos sintéticos de 500 estudiantes ocupan unos pocos MB; dimensiona según el número real de estudiantes y la retención de respaldos).

```bash
sudo apt update && sudo apt upgrade -y
sudo timedatectl set-timezone America/Bogota

# Docker Engine + plugin compose (script oficial de Docker)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"      # cierra la sesión SSH y vuelve a entrar
docker compose version               # debe responder (plugin v2 o superior)

# Cortafuegos: solo SSH y web
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

> Docker publica puertos saltándose `ufw`. Por eso UniHub publica la API y la base solo en `127.0.0.1`: no cambies esos `127.0.0.1:` de los archivos compose.

## 2. Copiar el código

Con git:

```bash
sudo mkdir -p /srv/unihub && sudo chown "$USER": /srv/unihub
git clone <url-del-repositorio> /srv/unihub
cd /srv/unihub
```

Sin git, desde tu máquina (excluye secretos, dependencias y respaldos):

```bash
rsync -av --exclude .env --exclude backups/ --exclude 'frontend/node_modules/' \
  --exclude 'frontend/.angular/' --exclude 'frontend/dist/' --exclude '.playwright-mcp/' \
  --exclude '__pycache__/' --exclude '.pytest_cache/' \
  ./ usuario@servidor:/srv/unihub/
```

## 3. Crear `.env` con secretos nuevos

```bash
cd /srv/unihub
cp .env.example .env
chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # para SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # para POSTGRES_PASSWORD
nano .env
```

Valores mínimos (detalle en [variables-de-entorno.md](variables-de-entorno.md)):

```bash
UNIHUB_ENV=production
SECRET_KEY=<nuevo>
POSTGRES_USER=unihub
POSTGRES_PASSWORD=<nuevo>
POSTGRES_DB=unihub
SESSION_COOKIE_SECURE=true
ACTIVATION_CODE_REQUIRED=true
TRUSTED_PROXIES=1
COMPOSE_FILE=compose.yaml:compose.prod.yaml
```

`TRUSTED_PROXIES=1` porque habrá un proxy inverso (Caddy o Nginx, paso 8) delante de la API; si además pones un balanceador de la nube delante del proxy, usa `2`.

Nunca copies el `.env` de desarrollo. `POSTGRES_PASSWORD` debe estar definido **antes** del primer arranque: solo se aplica al crear el volumen.

Con `COMPOSE_FILE` en `.env`, `docker compose …` usa automáticamente los archivos de producción. Los comandos de esta guía llevan los `-f` explícitos para que funcionen también sin esa línea.

## 4. Arrancar base de datos y API

```bash
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
docker compose -f compose.yaml -f compose.prod.yaml ps          # db y api "healthy" (api pasa por "health: starting" unos segundos)
docker compose -f compose.yaml -f compose.prod.yaml logs api    # "Esperando a PostgreSQL…", migraciones y arranque de gunicorn
curl http://127.0.0.1:5180/api/v1/health
```

## 5. Migraciones

El entrypoint de `api` ya ejecutó `flask db upgrade`. Compruébalo:

```bash
docker compose -f compose.yaml -f compose.prod.yaml exec api flask db current    # "0002 (head)" o la última revisión
```

Si vas a traer datos de otro servidor, salta al paso 9 antes de configurar la institución.

## 6. Configurar la institución real

```bash
docker compose -f compose.yaml -f compose.prod.yaml exec api flask unihub setup-university \
  --name "Nombre completo de la institución" \
  --short-name SIGLA \
  --domain institucion.edu.co \
  --city "Ciudad" \
  --rector-given-names "Nombres" \
  --rector-first-surname "PrimerApellido" \
  --rector-second-surname "SegundoApellido" \
  --rector-document <número>
```

Guarda el código de activación que imprime (se muestra una sola vez) y entrégalo al rector por un canal seguro. Si se pierde: `flask unihub issue-activation-code rector@institucion.edu.co`.

**No ejecutes `seed-demo` en producción.** Crea personas ficticias mezcladas con la institución real. Su `--reset` se niega a correr si hay personas no sintéticas (además del rector), pero eso no deshace una carga de demo hecha por error (ver [datos-sinteticos.md](datos-sinteticos.md)). Para una demo pública usa un servidor y una base aparte.

## 7. Compilar el frontend

En el servidor (o en una máquina de compilación, copiando después el resultado) con Node.js LTS reciente y npm:

```bash
cd /srv/unihub/frontend
npm ci
npm run build                   # configuración production por defecto
ls dist/frontend/browser        # index.html, main-*.js, styles-*.css…
```

El resultado es estático: lo sirve el proxy inverso. Cada vez que cambie el frontend, repite `npm ci && npm run build`.

## 8. Proxy inverso con HTTPS

Elige uno. Ambos envían `/api/*` a la API y sirven Angular con *fallback* a `index.html` para las rutas del cliente (`/acceso`, etc.).

### Opción A — Caddy (HTTPS automático)

```bash
sudo apt install -y caddy
sudo nano /etc/caddy/Caddyfile
```

```caddyfile
unihub.institucion.edu.co {
    encode zstd gzip

    handle /api/* {
        reverse_proxy 127.0.0.1:5180
    }

    handle {
        root * /srv/unihub/frontend/dist/frontend/browser
        try_files {path} /index.html
        file_server
    }

    header {
        Strict-Transport-Security "max-age=31536000; includeSubDomains"
        X-Content-Type-Options "nosniff"
        Referrer-Policy "strict-origin-when-cross-origin"
        X-Frame-Options "DENY"
    }
}
```

```bash
sudo systemctl reload caddy
```

Caddy obtiene y renueva el certificado de Let's Encrypt solo (el dominio debe resolver a la IP del servidor y los puertos 80/443 deben estar abiertos).

### Opción B — Nginx + Certbot

```bash
sudo apt install -y nginx certbot python3-certbot-nginx
sudo nano /etc/nginx/sites-available/unihub
```

```nginx
server {
    listen 80;
    server_name unihub.institucion.edu.co;

    root /srv/unihub/frontend/dist/frontend/browser;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:5180;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header X-Frame-Options "DENY" always;
}
```

```bash
sudo ln -s /etc/nginx/sites-available/unihub /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d unihub.institucion.edu.co --redirect
```

Certbot agrega el bloque `listen 443 ssl`, la redirección de HTTP a HTTPS y la renovación automática.

Nginx necesita permiso de lectura sobre `/srv/unihub/frontend/dist/frontend/browser` (y de paso en las carpetas superiores); si ves 403, revisa permisos o copia el build a `/var/www/unihub`.

### Después del proxy

- `SESSION_COOKIE_SECURE=true` y `TRUSTED_PROXIES=1` en `.env` (si los cambiaste ahora: `docker compose -f compose.yaml -f compose.prod.yaml up -d api`).
- Prueba: `curl https://unihub.institucion.edu.co/api/v1/health` y abre `https://unihub.institucion.edu.co/acceso`.
- Con `TRUSTED_PROXIES=1`, la API aplica `ProxyFix` y toma la IP del usuario de `X-Forwarded-For` y el esquema de `X-Forwarded-Proto` (Caddy los envía siempre; en Nginx los pone la configuración de arriba). Compruébalo tras iniciar sesión: `SELECT ip_address FROM user_sessions ORDER BY created_at DESC LIMIT 1;` debe mostrar tu IP pública, no una `172.x` de Docker. Sin esa variable verías la IP del proxy.
- La API no debe ser alcanzable sin pasar por el proxy (ya lo garantiza la publicación en `127.0.0.1`); de lo contrario un cliente podría falsificar `X-Forwarded-For`.

## 9. Mudar datos desde otro servidor

En el servidor de **origen**:

```bash
cd /ruta/a/UniHub
scripts/db/backup.sh
scp backups/unihub_AAAAMMDD-HHMMSS.dump usuario@servidor-nuevo:/srv/unihub/backups/
```

En el servidor **nuevo**, con el `.env` ya creado (paso 3) y **sin** ejecutar `setup-university`:

```bash
cd /srv/unihub
docker compose -f compose.yaml -f compose.prod.yaml up -d db
docker compose -f compose.yaml -f compose.prod.yaml stop api 2>/dev/null || true
scripts/db/restore.sh backups/unihub_AAAAMMDD-HHMMSS.dump unihub --yes
docker compose -f compose.yaml -f compose.prod.yaml up -d --build api   # aplica migraciones pendientes
docker compose -f compose.yaml -f compose.prod.yaml exec api flask db current
```

Detalles y verificación en [backups.md](backups.md#restaurar-en-un-servidor-nuevo). Las contraseñas de los usuarios siguen funcionando; `SECRET_KEY` puede ser nueva. Si el dominio público cambia, los usuarios solo tienen que entrar por la nueva URL (el dominio del **correo** institucional, `universities.email_domain`, no depende del dominio web).

Para minimizar pérdida de datos durante la mudanza: detén la API de origen (`docker compose stop api`), haz el respaldo, restáuralo en el nuevo, cambia el DNS y no vuelvas a arrancar la API de origen.

## 10. Respaldos y monitoreo

```bash
crontab -e
```

```
30 2 * * * cd /srv/unihub && scripts/db/backup.sh >> /var/log/unihub-backup.log 2>&1 && find /srv/unihub/backups -name 'unihub_*.dump' -mtime +14 -delete
```

Copia los respaldos fuera del servidor y prueba restaurarlos cada mes ([backups.md](backups.md)). Para monitoreo, consulta `https://<dominio>/api/v1/health` cada minuto (responde 200 con `"database": "ok"`).

Los contenedores tienen `restart: unless-stopped`: vuelven solos después de un reinicio del servidor, siempre que Docker arranque con el sistema (`sudo systemctl enable docker`, que el script de instalación ya deja activo).

## 11. Actualizar a una versión nueva

```bash
cd /srv/unihub
scripts/db/backup.sh                                              # siempre antes de actualizar
git pull                                                          # o rsync del código nuevo
docker compose -f compose.yaml -f compose.prod.yaml up -d --build api   # reconstruye y aplica migraciones
docker compose -f compose.yaml -f compose.prod.yaml logs --tail 50 api
cd frontend && npm ci && npm run build                            # si cambió el frontend
```

Si algo sale mal: vuelve al código anterior, restaura el respaldo previo con `restore.sh` y reconstruye.

## Base de datos administrada (nube)

La API acepta `DATABASE_URL` para conectarse a una base externa (RDS, Cloud SQL, Azure Database…). Sin embargo, `compose.yaml` hoy siempre levanta el servicio `db`, `api` depende de él, y el entrypoint espera a `POSTGRES_HOST`/`POSTGRES_PORT` (fijados a `db:5432`). Usar una base administrada requiere un archivo compose adicional que quite esa dependencia y ajuste esas variables; además, `scripts/db/backup.sh` y `restore.sh` asumen el contenedor `db` (con una base administrada usa las copias del proveedor o `pg_dump` contra su host).

## Lista de verificación

Servidor

- [ ] Docker y el plugin compose instalados; Docker arranca con el sistema.
- [ ] Cortafuegos: solo 22, 80 y 443 abiertos.
- [ ] Zona horaria y hora del sistema correctas.

Configuración

- [ ] `.env` creado desde `.env.example`, permisos `600`, no versionado.
- [ ] `SECRET_KEY` y `POSTGRES_PASSWORD` nuevos y aleatorios (≥ 48 caracteres).
- [ ] `UNIHUB_ENV=production`, `SESSION_COOKIE_SECURE=true`, `ACTIVATION_CODE_REQUIRED=true`, `TRUSTED_PROXIES=1`.
- [ ] `COMPOSE_FILE=compose.yaml:compose.prod.yaml` (evita arrancar el modo desarrollo por error).

Servicios

- [ ] `docker compose ps`: `db` y `api` healthy.
- [ ] `flask db current` en `(head)` (hoy `0002`).
- [ ] `curl http://127.0.0.1:5180/api/v1/health` → `"database": "ok"`.
- [ ] La base no tiene puerto publicado (`docker compose ps` no muestra `5432` en `db`).

Datos

- [ ] Institución creada con `setup-university` **o** datos restaurados desde respaldo (no ambos).
- [ ] Ningún `seed-demo` en producción (`SELECT count(*) FROM profiles WHERE is_synthetic` = 0).
- [ ] Código de activación del rector entregado por canal seguro; el rector entró y eligió contraseña.

Web

- [ ] Frontend compilado (`frontend/dist/frontend/browser`).
- [ ] Proxy con HTTPS válido; HTTP redirige a HTTPS.
- [ ] `/api/*` llega a la API; las rutas de Angular recargan bien (fallback a `index.html`).
- [ ] Inicio de sesión funciona por HTTPS (las cookies `Secure` llegan).

Operación

- [ ] Respaldo diario programado, con retención y copia fuera del servidor.
- [ ] Restauración de prueba realizada en una base temporal.
- [ ] Monitoreo de `/api/v1/health`.
