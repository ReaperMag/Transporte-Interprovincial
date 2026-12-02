# Ejecución con Docker

El backend (FastAPI) y el frontend (React servido con Nginx) se ejecutan en dos
contenedores definidos en `docker-compose.yml`.

## Requisitos

- Docker Desktop con Docker Compose v2.24 o superior.
- El archivo `apps/api/.env` con al menos `JWT_SECRET_KEY`, `ADMIN_EMAIL` y
  `ADMIN_PASSWORD`. Puedes partir de `apps/api/.env.example`. Si no existe, la
  API no podrá iniciar sesión.

## Encender el sistema

Desde la raíz del repositorio:

```bash
docker compose -f infra/docker/docker-compose.yml up --build -d
```

| Servicio | Dirección |
|---|---|
| Página web | http://localhost:8080 |
| API y documentación | http://localhost:8000/docs |

La página envía las llamadas a `/api` al contenedor de la API, así que no hace
falta configurar otra dirección.

## Versión de las imágenes

Las imágenes se etiquetan con la versión del sistema, por ejemplo
`transporte-interprovincial-api:1.2.2`. Para construir otra versión:

```bash
APP_VERSION=1.2.2 docker compose -f infra/docker/docker-compose.yml up --build -d
```

En PowerShell:

```powershell
$env:APP_VERSION="1.2.2"; docker compose -f infra/docker/docker-compose.yml up --build -d
```

## Datos

La base de datos SQLite y los archivos subidos se guardan en los volúmenes
`api-data` y `api-uploads`, así que se conservan al reiniciar los contenedores.

## Comandos útiles

```bash
# Ver los registros
docker compose -f infra/docker/docker-compose.yml logs -f

# Apagar el sistema
docker compose -f infra/docker/docker-compose.yml down

# Apagar y borrar también la base de datos y los archivos subidos
docker compose -f infra/docker/docker-compose.yml down -v
```
