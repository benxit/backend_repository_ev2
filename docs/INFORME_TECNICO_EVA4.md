# Informe Técnico — Evaluación Sumativa 4: Aplicación API RESTful

**SGR La Serena** · Programación Back End (TI3V41) · INACAP La Serena · Primavera 2026
Estudiante: _(nombre completo)_ · RUT: _(rut)_ · Docente: Alex Díaz Araos · Fecha: _(fecha)_

> Las secciones marcadas con 📸 deben completarse con capturas de pantalla propias.
> Este informe complementa a `DOCUMENTO_TECNICO.md` (Evaluación 3), que sigue vigente para la aplicación web.

---

## 1. Introducción

### 1.1 Descripción general del proyecto
El SGR (Sistema de Gestión de Resultados) de las delegaciones municipales de La Serena registra y da seguimiento a
las **atenciones ciudadanas**. En la Evaluación 3 se construyó la aplicación web (Django Templates) con cuatro
mantenedores —Delegaciones, Cargos, Servicios y Funcionarios—, la transacción *Registro de Atención Ciudadana* y
tres perfiles (Administrador, Supervisor, Administrativo).

En esta evaluación la organización necesita **integrar el sistema con aplicaciones externas, plataformas móviles y
servicios corporativos**. Para ello se extendió el mismo proyecto con una **API RESTful** que expone los mantenedores y
la transacción en JSON, protegida con **JWT**, documentada con **Swagger/OpenAPI** y desplegada en **AWS EC2**.
Nada de la aplicación web se eliminó: web y API conviven en el mismo proyecto y comparten modelos, validaciones,
perfiles y permisos.

### 1.2 Alcance
| Requisito de la evaluación | Dónde se cumple |
|---|---|
| Mantenedor 1 y 2 con GET, POST, PUT, DELETE | `/api/funcionarios/`, `/api/servicios/` (además `/api/delegaciones/` y `/api/cargos/`) |
| Transacción accesible por API (consultar, registrar, modificar, eliminar) | `/api/atenciones/` + cambio de estado + historial |
| Django REST Framework | `config/settings.py`, app `api` |
| JWT con SimpleJWT (token, renovación, protección, validación) | `api/autenticacion.py` |
| Seguridad apoyada en IA | Sección 4.4 |
| Respuestas JSON, códigos HTTP, excepciones, mensajes | `api/excepciones.py` |
| Datos sensibles por perfil | Sección 4.3 |
| Swagger operativo con Authorize | `/api/swagger/` |
| Despliegue en EC2 | Sección 6 y `docs/DESPLIEGUE_AMAZON_LINUX.md` |

---

## 2. Arquitectura de la solución

```mermaid
flowchart LR
    subgraph Clientes
        W[Navegador<br/>aplicación web]
        S[Swagger UI /<br/>Postman / curl]
        X[Apps externas<br/>móviles / servicios]
    end
    subgraph EC2["AWS EC2 (Amazon Linux 2023)"]
        N[Nginx :80<br/>archivos estáticos y proxy]
        G[Gunicorn<br/>entorno virtual venv]
        subgraph D["Proyecto Django (config)"]
            T[Templates + sesión<br/>usuarios / organizacionApp / atencionApp]
            A["API REST (app api)<br/>DRF + SimpleJWT + drf-spectacular"]
        end
        DB[(MariaDB / MySQL<br/>sgr_templates)]
    end
    W -->|HTTP / sesión| N
    S -->|HTTP + Bearer JWT| N
    X -->|HTTP + Bearer JWT| N
    N --> G --> T
    G --> A
    T --> DB
    A --> DB
```

- **Cliente web:** consume las vistas con Django Templates (login por sesión).
- **API REST:** bajo `/api/`, autenticación por token JWT, solo JSON.
- **Django:** un único proyecto; la API usa los mismos modelos y las mismas reglas que la web.
- **Base de datos:** MySQL/MariaDB instalada **en la misma EC2** (el puerto 3306 permanece cerrado).
- **AWS EC2:** Nginx (puerto 80) entrega estáticos y reenvía a Gunicorn, que corre dentro del entorno virtual.

### Flujo de una petición autenticada
```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as API (/api)
    participant J as SimpleJWT
    participant DB as Base de datos
    C->>A: POST /api/token/ {usuario, contraseña}
    A->>DB: valida credenciales y perfil
    A-->>C: 200 {access, refresh, rol}
    C->>A: GET /api/funcionarios/ (Authorization: Bearer access)
    A->>J: valida firma, vigencia y tipo de token
    A->>A: permisos del perfil (view/add/change/delete)
    A->>DB: consulta
    A-->>C: 200 JSON (campos según perfil)
    C->>A: POST /api/token/refresh/ {refresh}
    A-->>C: 200 {access nuevo, refresh nuevo} (el anterior queda en lista negra)
```

---

## 3. Implementación de Django REST Framework

### 3.1 Configuración (`config/settings.py`)
Paquetes (en `requirements.txt`): `djangorestframework`, `djangorestframework-simplejwt`, `drf-spectacular`.

- `INSTALLED_APPS`: `rest_framework`, `rest_framework_simplejwt`, `rest_framework_simplejwt.token_blacklist`,
  `drf_spectacular` y la app propia `api`.
- `REST_FRAMEWORK`:
  - autenticación **solo JWT** y permiso por defecto `IsAuthenticated` (todo endpoint es privado salvo que se
    declare lo contrario);
  - **solo renderer JSON** (se desactiva la API navegable HTML);
  - paginación (10 por página), búsqueda y ordenamiento;
  - límites de peticiones (throttling) y manejador de excepciones propio.
- `SIMPLE_JWT`: access de 30 min, refresh de 1 día, rotación con lista negra, firma HS256.
- `SPECTACULAR_SETTINGS`: título, descripción, esquema de seguridad Bearer y etiquetas.

Los valores sensibles o ajustables se leen del `.env` (ver `.env.example`).

### 3.2 Serializers (`api/serializers.py`)
| Serializer | Uso |
|---|---|
| `DelegacionSerializer`, `CargoSerializer`, `ServicioSerializer` | Mantenedores sin datos sensibles |
| `FuncionarioSerializer` / `FuncionarioPublicoSerializer` | Completo (Administrador) / público |
| `AtencionSerializer` / `AtencionPublicaSerializer` | Completo / sin datos de contacto del vecino |
| `CambioEstadoSerializer` | Entrada del cambio de estado |
| `SeguimientoSerializer` | Historial de una atención |
| `FiltroAtencionSerializer` | Valida y documenta los parámetros de consulta |
| `ErrorSerializer`, `MensajeSerializer` | Documentan en Swagger el formato de errores y mensajes |

Las validaciones son las mismas que las de los formularios web: RUN con dígito verificador y normalización,
teléfonos, fechas (no futuras; atención de máximo 30 días atrás), código de servicio, unicidad sin distinguir
mayúsculas, registros activos, **el responsable debe pertenecer a la delegación** y **un vecino no puede tener dos
solicitudes abiertas del mismo servicio**.

### 3.3 Endpoints (`api/views.py`, `api/urls.py`)
Un `ModelViewSet` por recurso: `GET` lista y detalle, `POST`, `PUT`, `PATCH` y `DELETE`. Tabla completa en
`docs/API.md`. Particularidades de la transacción de **Atenciones**:

1. **Crear** (`POST`): dentro de `transaction.atomic()` guarda la atención (folio `AT-AAAA-000001`, fecha
   comprometida = fecha + plazo del servicio, usuario que registra) y su primer seguimiento. El `estado` y el
   `folio` no se pueden forzar desde el cliente.
2. **Modificar** (`PUT`/`PATCH`): solo si la atención está *Ingresada* (si no, 409).
3. **Cambiar estado** (`POST /atenciones/{id}/cambiar-estado/`): valida la transición, exige observación, bloquea
   la fila (`select_for_update`) y registra el historial.
4. **Eliminar**: solo el Administrador; se elimina también el historial.
5. **Alcance por perfil**: el Administrativo solo ve las atenciones que registró (las ajenas responden 404).

📸 Capturas: estructura del proyecto (carpeta `api/`), `settings.py` con `REST_FRAMEWORK` y `SIMPLE_JWT`,
`serializers.py`, `urls.py`.

---

## 4. Seguridad

### 4.1 JWT (`api/autenticacion.py`)
| Elemento | Detalle |
|---|---|
| Obtener token | `POST /api/token/` → `access`, `refresh`, `rol` |
| Renovar | `POST /api/token/refresh/` → nuevo `access` y nuevo `refresh` (rotación) |
| Verificar | `POST /api/token/verify/` |
| Revocar | `POST /api/token/revoke/` → el refresh queda en lista negra (cierre de sesión) |
| Protección | Todos los endpoints exigen `Authorization: Bearer <access>` → sin token **401** |
| Validación | Firma, vigencia y tipo: un *refresh* no sirve como *access* |

📸 Capturas: respuesta de `/api/token/` (access y refresh), uso del access en un endpoint protegido (200), la
misma llamada sin token (401), renovación con el refresh y reintento con el refresh viejo (401).

### 4.2 Control de permisos (`api/permisos.py`)
Se reutilizan los grupos de la Evaluación 3 y los permisos nativos `view/add/change/delete` de cada modelo:

- `TienePerfil`: un usuario sin perfil no usa la API aunque tenga token (403).
- `PermisosDeModelo`: `GET→view`, `POST→add`, `PUT/PATCH→change`, `DELETE→delete` (el `DjangoModelPermissions`
  original no exige `view` para consultar).
- `PuedeCambiarEstado`: solo Administrador y Supervisor.

| Recurso | Administrador | Supervisor | Administrativo |
|---|---|---|---|
| Delegaciones y Cargos | CRUD | solo ver | 403 |
| Servicios y Funcionarios | CRUD | ver, crear, modificar | solo ver |
| Atenciones | CRUD, ve todas | ver, crear, modificar, cambiar estado, ve todas | ver y crear, solo las suyas |

### 4.3 Protección de datos sensibles
Estrategia: **serializers diferenciados + respuesta protegida + restricciones de búsqueda**.

| Entidad | Campos sensibles (solo Administrador) | Lo que ve el resto |
|---|---|---|
| Funcionario | `run`, `sexo`, `email`, `telefono`, `fecha_ingreso`, `creado` | `id, nombre, paterno, materno, nombre_completo, cargo, delegacion, foto, activo` |
| Atención | `vecino_run`, `vecino_telefono`, `vecino_email` | el resto de los campos operacionales |
| Usuario | la contraseña **nunca** se expone en ninguna respuesta | — |

1. Para **consultar**, `get_serializer_class` entrega el serializer público a quien no es Administrador.
2. Para **escribir**, un perfil con permiso (p. ej. Supervisor) envía los datos completos, pero la respuesta pasa por
   `SerializadorProtegido.to_representation`, que quita los campos sensibles.
3. **No se puede inferir un dato oculto por tanteo:** la búsqueda y el orden de funcionarios solo admiten campos
   públicos, y buscar atenciones por RUN del vecino solo funciona para el Administrador.

📸 Capturas: mismo `GET /api/funcionarios/` con `admin` (todos los campos) y con `supervisor` (sin sensibles); mismo
`GET /api/atenciones/` con ambos.

### 4.4 Recomendaciones obtenidas mediante IA y cómo se aplicaron
Herramienta: Claude (Anthropic). _Completa con tus propios prompts y capturas de las respuestas._

| # | Área | Recomendación | Aplicación en el proyecto |
|---|---|---|---|
| 1 | Protección de endpoints | Denegar por defecto: `IsAuthenticated` global y no depender de que cada vista lo recuerde | `DEFAULT_PERMISSION_CLASSES`; solo `/api/`, token y Swagger quedan públicos |
| 2 | Restricción de permisos | No confiar en el rol del token: validar permisos en cada petición contra la base de datos | Permisos de Django evaluados por petición (`PermisosDeModelo`); el claim `rol` es solo informativo |
| 3 | Configuración JWT | Access de vida corta, refresh con rotación y lista negra, revocación explícita | 30 min / 1 día, `ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`, `/api/token/revoke/` |
| 4 | Configuración JWT | No poner datos personales en el payload (el JWT va firmado, no cifrado) | El token solo lleva `user_id`, `username` y `rol` |
| 5 | Configuración JWT | La clave de firma no puede ser la de ejemplo en producción | `settings.py` aborta con `DEBUG=False` si el `SECRET_KEY` es el de ejemplo |
| 6 | Autenticación | Frenar la fuerza bruta y no revelar si falló el usuario o la clave | Límite de 10 intentos/min por IP en `/api/token/` (por proceso de Gunicorn: con 3 workers el máximo real es mayor); mismo mensaje en ambos casos |
| 7 | Autenticación | Solo usuarios activos y con perfil obtienen token | Verificación de `is_active` y de perfil antes de emitir tokens |
| 8 | Validación de datos | Validar en servidor, normalizar y no aceptar `estado`/`folio` del cliente | Serializers con validaciones; `estado`, `folio`, `fecha_compromiso` son solo lectura |
| 9 | Validación de datos | Validar los parámetros de consulta y archivos subidos | `FiltroAtencionSerializer`; foto máx. 2 MB |
| 10 | Manejo seguro de errores | Nunca devolver trazas ni mensajes internos; registrar en el servidor | `manejador_excepciones`: 500 genérico, detalle en el log |
| 11 | Manejo seguro de errores | Errores consistentes para facilitar el consumo | Mismo JSON `{codigo, error, mensaje, detalle}` en todos los errores |
| 12 | Exposición de datos | Mínimo privilegio en la respuesta (serializers por perfil) | Sección 4.3 |
| 13 | Exposición de datos | Limitar búsqueda y orden a campos públicos | `search_fields` y `ordering_fields` explícitos |
| 14 | Buenas prácticas | `DEBUG=False`, `ALLOWED_HOSTS`, secretos en `.env`, HTTPS con cookies seguras y HSTS cuando aplique | `.env`, variable `HTTPS`, no se publica Django Admin |
| 15 | Buenas prácticas | Limitar peticiones y fijar la IP real tras el proxy | Throttling `anon/user/token` y `NUM_PROXIES=1` en EC2 |
| 16 | Buenas prácticas | Fijar versiones de dependencias y de los recursos externos | `requirements.txt` con versiones exactas; Swagger UI/ReDoc con versión fija |

### 4.5 Manejo de errores y códigos HTTP
Todos los endpoints responden JSON con el código HTTP adecuado: 200, 201, 400, 401, 403, 404, 405, 409, 429 y 500
(tabla y ejemplos en `docs/API.md`). Las rutas inexistentes bajo `/api/` también responden JSON; el resto del sitio
conserva sus páginas HTML.

---

## 5. Swagger / OpenAPI

### 5.1 Configuración
- `drf-spectacular` genera el esquema OpenAPI 3 (`/api/schema/`) y sirve **Swagger UI** (`/api/swagger/`) y
  **ReDoc** (`/api/redoc/`).
- Esquema de seguridad `jwtAuth` (HTTP Bearer, JWT): habilita el botón **Authorize**.
- Cada endpoint documenta resumen, descripción, parámetros (paginación, `search`, `ordering`, filtros), cuerpo de
  entrada, **ejemplos JSON** de solicitud y de error, y las respuestas posibles (200/201/400/401/403/404/409).
  Ver `api/documentacion.py` y los `help_text` de `api/serializers.py`.

### 5.2 Evidencias
📸 Swagger UI con todos los recursos · 📸 `POST /api/token/` ejecutado desde Swagger · 📸 cuadro **Authorize** con el
token pegado · 📸 un endpoint protegido ejecutado con éxito tras Authorize · 📸 el mismo endpoint antes de autorizar
(401) · 📸 un `POST` con ejemplo JSON · 📸 un 403 con el perfil `administrativo`.

---

## 6. AWS EC2

Procedimiento completo en `docs/DESPLIEGUE_AMAZON_LINUX.md` (secciones 0 a 9).

### 6.1 Configuración de la instancia
| Elemento | Valor |
|---|---|
| Sistema | Amazon Linux 2023 |
| Acceso remoto | SSH (llave `.pem`) o EC2 Instance Connect |
| Grupo de seguridad | SSH 22 (mi IP), HTTP 80 (0.0.0.0/0), 8000 solo para prueba rápida; **3306 cerrado** |
| Entorno virtual | `~/SGR_Templates/venv` (Python 3.11) |
| Servidor | Gunicorn (servicio `sgr` en systemd) + Nginx |
| Base de datos | MariaDB en la misma instancia, migraciones ejecutadas |
| IP pública / DNS | `54.173.69.222` |

### 6.2 Servicios disponibles en la nube
| Servicio | URL |
|---|---|
| Aplicación web | `http://54.173.69.222/` |
| Endpoints RESTful | `http://54.173.69.222/api/` |
| Swagger / OpenAPI | `http://54.173.69.222/api/swagger/` |
| JWT | `http://54.173.69.222/api/token/` |

### 6.3 Evidencias
📸 Instancia EC2 en estado *running* (IP pública y grupo de seguridad) · 📸 acceso remoto (SSH o Instance Connect) ·
📸 `source venv/bin/activate` y `pip list` · 📸 `systemctl status sgr` y `nginx` · 📸 base de datos con las tablas
(`SHOW TABLES;` o phpMyAdmin) · 📸 aplicación web desde la IP pública · 📸 Swagger ejecutándose desde AWS ·
📸 obtención de token y consumo de endpoints desde la IP pública.

---

## 7. Pruebas
`python manage.py test` ejecuta **100 pruebas**: 42 de la Evaluación 3 (aplicación web) y 58 de la API
(`api/tests.py`), que cubren obtención/renovación/revocación de tokens, endpoints protegidos (401), permisos por
perfil (403), ocultamiento de datos sensibles, CRUD de los mantenedores, la transacción completa, validaciones,
errores JSON (400, 404, 405, 409, 429, 500), el esquema OpenAPI y que la aplicación web no se vea alterada.

📸 Captura de la ejecución de las pruebas.

---

## 8. Evidencia de uso de Inteligencia Artificial
| # | Prompt utilizado | Respuesta obtenida (resumen) | Aplicación en el proyecto |
|---|---|---|---|
| 1 | "completa según lo que te pide la eva 4, sin borrar nada de lo que había anteriormente" | Diseño de la app `api`, DRF, JWT, Swagger y pruebas | `api/`, `config/settings.py` |
| 2 | "esta todo lo que pide la evaluacion 4?" | Revisión contra la rúbrica: se detectó que renovar el token gastaba los intentos de login y que Swagger mostraba la clave demo | `api/autenticacion.py`, `api/tests.py` |
| 3 | _(agrega los tuyos)_ | | |

## 9. Conclusiones
_(Reflexión técnica propia: qué aprendiste sobre APIs REST, JWT y despliegue en la nube, qué dificultades tuviste
—por ejemplo ALLOWED_HOSTS, Nginx o el cambio de IP en AWS Academy— y cómo las resolviste.)_
