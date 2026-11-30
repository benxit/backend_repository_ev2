# SGR La Serena — Aplicación web con CRUD (Django Templates)

Evaluación Sumativa N°3 · Programación Back End (TI3041) · INACAP La Serena · Primavera 2026

Sistema de Gestión de Resultados para las **delegaciones municipales de La Serena**: registro y seguimiento de
atenciones ciudadanas, con mantenedores de delegaciones, cargos, servicios y funcionarios.
Toda la operación se hace desde **páginas propias con Django Templates + Bootstrap** (Django Admin no se usa).

## Tecnologías

Django 5.2 · Django ORM · MySQL (WAMP / EC2) · Django Templates · Bootstrap 5 · Formularios Django ·
autenticación, grupos y permisos de Django · Pillow (fotos) · python-dotenv (variables de entorno).

## Qué incluye (requisitos de la evaluación)

| Requisito | Implementación |
|---|---|
| Inicio y cierre de sesión | `/` (login), cierre por POST, vistas protegidas con `@login_required` |
| 3 perfiles con permisos diferenciados | Grupos **Administrador**, **Supervisor**, **Administrativo** (`usuarios/roles.py`) |
| Restricción por perfil | `@permission_required` y `@role_required` en cada vista + menú según `perms` |
| Gestión de usuarios | Crear, buscar, modificar, asignar perfil y eliminar (solo Administrador) |
| Recuperación de contraseña por correo | Solicitud → correo con enlace y token seguro → nueva contraseña → confirmación |
| Dashboard por perfil | 3 paneles distintos (`templates/usuarios/dashboard_*.html`) |
| Mantenedores (mínimo 2) | **4**: Delegaciones, Cargos, Servicios y Funcionarios (con foto). Crear, buscar, listar, modificar y eliminar |
| Transacción (mínimo 1) | **Registro de Atención Ciudadana** + seguimiento de estados: relaciona Delegación, Servicio, Funcionario y Usuario |
| Validaciones | RUN con dígito verificador, duplicados, fechas, teléfonos, reglas de negocio (ver formularios) |
| Variables de entorno | `.env` (ver `.env.example`) |
| Pruebas | 42 pruebas automatizadas: `python manage.py test` |

## Perfiles y permisos

| Funcionalidad | Administrador | Supervisor | Administrativo |
|---|:-:|:-:|:-:|
| Gestión de usuarios y perfiles | ✅ | ❌ | ❌ |
| Delegaciones y Cargos | CRUD completo | Solo ver | ❌ |
| Servicios y Funcionarios | CRUD completo | Ver, crear, modificar (sin eliminar) | Solo ver |
| Registrar atenciones | ✅ | ✅ | ✅ |
| Ver atenciones | Todas | Todas | Solo las que registró |
| Cambiar estado de una atención | ✅ | ✅ | ❌ |
| Modificar atención (solo "Ingresada") | ✅ | ✅ | ❌ |
| Eliminar atenciones | ✅ | ❌ | ❌ |

## Instalación en tu PC (WAMP)

1. Enciende **WAMP** (ícono verde) y en **phpMyAdmin → SQL** ejecuta `docs/crear_bd.sql`
   (o solo `CREATE DATABASE sgr_templates CHARACTER SET utf8mb4;`).
2. En la carpeta del proyecto (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

3. Revisa el `.env`: con WAMP normalmente `DB_USER=root` y `DB_PASSWORD=` vacío.
4. Crea las tablas, los perfiles y los datos de prueba, y levanta el servidor:

```powershell
python manage.py migrate
python manage.py cargar_datos
python manage.py runserver
```

> Si `python` no se reconoce en tu PC, usa la ruta del entorno: `.\venv\Scripts\python.exe manage.py runserver`.
> No uses `py manage.py ...`: el lanzador `py` ignora el entorno virtual.

Abre <http://127.0.0.1:8000> e ingresa con:

| Usuario | Perfil | Contraseña |
|---|---|---|
| `admin` | Administrador | la de `DEMO_PASSWORD` en `.env` (por defecto `LaSerena2026`) |
| `supervisor` | Supervisor | ídem |
| `administrativo` | Administrativo | ídem |

Para probar la recuperación de contraseña con un correo real, entra como `admin`, edita un usuario y ponle **tu correo**.

## Correo (recuperación de contraseña)

- Sin configurar: el correo se imprime en la **consola** donde corre `runserver` (copia el enlace desde ahí).
- Con Gmail: activa la verificación en 2 pasos → *Contraseñas de aplicación* → crea una y en el `.env` completa
  `EMAIL_HOST=smtp.gmail.com`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (las 16 letras) y `DEFAULT_FROM_EMAIL`.

## Despliegue en AWS EC2

Ver [`docs/DESPLIEGUE_AMAZON_LINUX.md`](docs/DESPLIEGUE_AMAZON_LINUX.md) (Amazon Linux 2023, el usado en el proyecto) o [`docs/DESPLIEGUE_EC2.md`](docs/DESPLIEGUE_EC2.md) (Ubuntu). **Importante:** en EC2 la base de datos debe ser un MySQL
instalado en la misma EC2 (phpMyAdmin/WAMP de tu PC no es accesible desde la nube).

## API RESTful (Evaluación Sumativa 4)

La misma aplicación expone ahora sus mantenedores y la transacción como **API RESTful en JSON**, con **Django REST
Framework**, autenticación **JWT** (SimpleJWT) y documentación **Swagger/OpenAPI**. La aplicación web de la
Evaluación 3 sigue funcionando igual; web y API comparten modelos, validaciones, perfiles y permisos.

| | |
|---|---|
| Swagger UI | `/api/swagger/` (botón **Authorize** para pegar el token) |
| ReDoc / esquema | `/api/redoc/` · `/api/schema/` |
| Obtener / renovar token | `POST /api/token/` · `POST /api/token/refresh/` (también `/verify/` y `/revoke/`) |
| Recursos | `/api/delegaciones/` · `/api/cargos/` · `/api/servicios/` · `/api/funcionarios/` · `/api/atenciones/` |
| Operaciones | `GET` (lista y detalle) · `POST` · `PUT`/`PATCH` · `DELETE`, con códigos HTTP y errores en JSON |
| Datos sensibles | El **Administrador** recibe todos los campos; **Supervisor** y **Administrativo** reciben solo los públicos (sin RUN, correos ni teléfonos) |

Prueba rápida (después de `migrate` y `cargar_datos`):

```powershell
python manage.py migrate
python manage.py cargar_datos
python manage.py runserver
```
Abre <http://127.0.0.1:8000/api/swagger/>, ejecuta `POST /api/token/` con `admin` / `LaSerena2026`, copia el `access`,
pulsa **Authorize** y prueba los endpoints. Guía completa en [`docs/API.md`](docs/API.md); informe de la evaluación en
[`docs/INFORME_TECNICO_EVA4.md`](docs/INFORME_TECNICO_EVA4.md); despliegue en EC2 en la sección 9 de
[`docs/DESPLIEGUE_AMAZON_LINUX.md`](docs/DESPLIEGUE_AMAZON_LINUX.md).

Con `DEBUG=False` el `SECRET_KEY` del `.env` debe ser propio (firma los tokens): Django no arranca con la clave de ejemplo.
Pruebas: `python manage.py test` ejecuta 100 (42 de la web + 58 de la API).

## Estructura

```
SGR_Templates/
├── config/            settings (lee .env), urls (sin admin/)
├── usuarios/          login, logout, recuperación, dashboards, gestión de usuarios, roles y permisos
│   ├── roles.py           tabla de permisos por perfil
│   ├── decorators.py      @role_required
│   └── management/commands/  crear_roles, cargar_datos
├── organizacionApp/   mantenedores: Delegación, Cargo, Servicio, Funcionario
├── atencionApp/       transacción: Atención + Seguimiento
├── api/               API RESTful (Eva 4): serializers, vistas, JWT, permisos, errores, Swagger y pruebas
├── templates/         base.html, login, registration/, usuarios/, organizacion/, atencion/
├── static/            Bootstrap 5, css/sgr.css, imágenes
├── media/             fotos de funcionarios
└── docs/              crear_bd.sql, DESPLIEGUE_EC2.md, DOCUMENTO_TECNICO.md, API.md, INFORME_TECNICO_EVA4.md
```

## Pruebas

```powershell
python manage.py test
```
Cubren login/logout, acceso por perfil, flujo completo de recuperación de contraseña, CRUD y búsqueda de los
4 mantenedores, validaciones y la transacción (registro, reglas de negocio, cambios de estado y alcance por perfil).
