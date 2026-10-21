# Documento Técnico — SGR La Serena

**Evaluación Sumativa N°3 · Aplicación web con CRUD** · Programación Back End (TI3041) · INACAP La Serena
Estudiante: _(nombre)_ · RUT: _(rut)_ · Docente: Alex Díaz Araos · Fecha: _(fecha)_

> Las secciones marcadas con 📸 deben completarse con capturas de pantalla.

---

## 1. Descripción del proyecto

### 1.1 Objetivo
Desarrollar una aplicación web en Django que centralice el registro y seguimiento de las **atenciones ciudadanas**
de las delegaciones municipales de La Serena, administrando sus delegaciones, cargos, servicios y funcionarios
mediante interfaces propias (Django Templates), con autenticación y permisos por perfil.

### 1.2 Problemática abordada
Las delegaciones territoriales (Centro, Avenida del Mar, La Antena, Las Compañías, La Pampa y Rural) reciben
solicitudes de vecinos que hoy se registran de forma dispersa. No existe un registro único con responsable,
plazo de respuesta ni historial, lo que impide saber qué solicitudes están vencidas y quién debe resolverlas.

### 1.3 Funcionalidades desarrolladas
- Inicio y cierre de sesión; vistas protegidas.
- Tres perfiles (Administrador, Supervisor, Administrativo) con permisos diferenciados.
- Gestión de usuarios: crear, buscar, modificar, asignar perfil, desactivar y eliminar.
- Recuperación de contraseña por correo electrónico con token seguro.
- Dashboard distinto para cada perfil.
- 4 mantenedores con CRUD completo y búsqueda: Delegaciones, Cargos, Servicios y Funcionarios (con fotografía).
- Transacción **Registro de Atención Ciudadana** y su **seguimiento de estados**.
- Evolución respecto de la Evaluación 2: se eliminó la dependencia de Django Admin (no tiene URL publicada).

---

## 2. Seguridad

### 2.1 Estructura de roles
Los perfiles son **Grupos de Django**. Se crean automáticamente después de `migrate` (y con `python manage.py crear_roles`)
a partir de la tabla de `usuarios/roles.py`.

| Perfil | Nivel | Descripción |
|---|---|---|
| Administrador | Acceso total | Todos los mantenedores, todas las transacciones, gestión de usuarios y visión global. |
| Supervisor | Intermedio | Gestiona funcionarios y servicios (sin eliminar), consulta delegaciones y cargos, supervisa y cambia el estado de todas las atenciones. |
| Administrativo | Mínimo | Registra atenciones y consulta solo las suyas; ve funcionarios y servicios en modo lectura. |

### 2.2 Permisos implementados
Se usan los permisos nativos `view / add / change / delete` de cada modelo, más dos permisos propios del modelo Atencion:
`cambiar_estado_atencion` y `ver_todas_atencion`.

| Modelo | Administrador | Supervisor | Administrativo |
|---|---|---|---|
| Delegación | view, add, change, delete | view | — |
| Cargo | view, add, change, delete | view | — |
| Servicio | view, add, change, delete | view, add, change | view |
| Funcionario | view, add, change, delete | view, add, change | view |
| Atención | view, add, change, delete, cambiar_estado, ver_todas | view, add, change, cambiar_estado, ver_todas | view, add |
| Seguimiento | view, add, change, delete | view, add | view |
| Usuario (auth.User) | view, add, change, delete | — | — |

Cómo se aplican:
- **En el servidor** (la protección real): `@login_required`, `@permission_required(..., raise_exception=True)` y
  `@role_required('Administrador')` (`usuarios/decorators.py`). Sin permiso → página 403.
- **En las plantillas**: el menú, los botones y las tarjetas del dashboard se muestran según `perms` y el perfil.
- **Por datos**: el perfil Administrativo solo obtiene sus propias atenciones (filtro en la consulta).

### 2.3 Flujo de autenticación

```mermaid
flowchart LR
    A[Usuario abre /] --> B{¿Sesión activa?}
    B -- Sí --> D[Dashboard según perfil]
    B -- No --> C[Login: usuario + contraseña]
    C -- Incorrecto --> C
    C -- Sin perfil --> C
    C -- Correcto --> D
    D --> E[Vista protegida]
    E -- Sin permiso --> F[403 Acceso restringido]
    D --> G[Cerrar sesión POST] --> C
    C --> H[¿Olvidaste tu contraseña?]
    H --> I[Ingresa correo] --> J[Correo con enlace + token]
    J --> K{¿Token válido y vigente?}
    K -- No --> L[Enlace inválido] --> H
    K -- Sí --> M[Nueva contraseña] --> N[Confirmación] --> C
```

Detalles de seguridad: contraseñas con hash (PBKDF2), validadores de contraseña de Django, token de un solo uso que
vence en 1 hora, la recuperación no revela si un correo existe, cierre de sesión por POST con CSRF, protección CSRF en
todos los formularios y redirección `next` solo hacia páginas internas.

📸 Captura: login · 📸 Captura: recuperación (solicitud, correo recibido, nueva contraseña, ingreso exitoso)

---

## 3. Base de datos

Motor: **MySQL** (WAMP en desarrollo, MySQL en EC2 en producción). Tablas creadas con migraciones de Django.

### 3.1 Modelo entidad-relación

```mermaid
erDiagram
    DELEGACIONES ||--o{ FUNCIONARIOS : "tiene"
    CARGOS ||--o{ FUNCIONARIOS : "asignado a"
    DELEGACIONES ||--o{ ATENCIONES : "recibe"
    SERVICIOS ||--o{ ATENCIONES : "se solicita en"
    FUNCIONARIOS ||--o{ ATENCIONES : "es responsable de"
    AUTH_USER ||--o{ ATENCIONES : "registra"
    ATENCIONES ||--o{ SEGUIMIENTOS : "historial"
    AUTH_USER ||--o{ SEGUIMIENTOS : "realiza"
    AUTH_USER }o--o{ AUTH_GROUP : "perfil"
    AUTH_GROUP }o--o{ AUTH_PERMISSION : "permisos"

    DELEGACIONES { bigint id PK
        varchar nombre UK
        varchar sector
        varchar direccion
        varchar telefono
        bool activa }
    CARGOS { bigint id PK
        varchar nombre UK
        varchar descripcion }
    SERVICIOS { bigint id PK
        varchar codigo UK
        varchar nombre
        varchar tipo
        smallint plazo_dias
        bool activo }
    FUNCIONARIOS { bigint id PK
        varchar run UK
        varchar nombre
        varchar paterno
        varchar materno
        varchar email
        date fecha_ingreso
        bigint cargo_id FK
        bigint delegacion_id FK
        varchar foto
        bool activo }
    ATENCIONES { bigint id PK
        varchar folio UK
        date fecha
        bigint delegacion_id FK
        bigint servicio_id FK
        bigint funcionario_id FK
        varchar vecino_run
        varchar vecino_nombre
        text descripcion
        varchar prioridad
        varchar estado
        date fecha_compromiso
        int registrado_por_id FK }
    SEGUIMIENTOS { bigint id PK
        bigint atencion_id FK
        datetime fecha
        varchar estado_anterior
        varchar estado_nuevo
        varchar observacion
        int usuario_id FK }
```

### 3.2 Relaciones implementadas
| Relación | Tipo | Al eliminar |
|---|---|---|
| Funcionario → Cargo | N:1 | `RESTRICT`: no se borra un cargo con funcionarios |
| Funcionario → Delegación | N:1 | `RESTRICT` |
| Atención → Delegación / Servicio / Funcionario | N:1 | `RESTRICT`: no se pierde historia |
| Atención → Usuario que registra | N:1 | `SET_NULL` |
| Seguimiento → Atención | N:1 | `CASCADE` |
| Usuario ↔ Grupo ↔ Permiso | N:M | tablas de Django |

📸 Capturas de las tablas en phpMyAdmin: `delegaciones`, `cargos`, `servicios`, `funcionarios`, `atenciones`,
`seguimientos`, `auth_user`, `auth_group`, `auth_group_permissions`.

---

## 4. Transacción: Registro de Atención Ciudadana

1. El usuario completa el formulario: fecha, delegación, servicio, funcionario responsable, prioridad y datos del vecino.
2. Validaciones: RUN con dígito verificador, fecha no futura y de máximo 30 días atrás, nombre sin números,
   descripción mínima, teléfono válido, **el responsable debe pertenecer a la delegación** y
   **el vecino no puede tener otra solicitud abierta del mismo servicio**.
3. Se guarda dentro de `transaction.atomic()`: la atención (con folio `AT-AAAA-000001` y fecha comprometida
   = fecha + plazo del servicio) y su primer registro de seguimiento.
4. Supervisor/Administrador cambian el estado (Ingresada → En proceso → Resuelta / Anulada) con observación
   obligatoria; cada cambio queda en `seguimientos` con usuario y fecha.

📸 Captura: formulario de registro · 📸 Captura: detalle con historial · 📸 Captura: listado con filtros

---

## 5. Evidencia de interfaces
📸 Login · 📸 Recuperación de contraseña · 📸 Dashboard Administrador · 📸 Dashboard Supervisor ·
📸 Dashboard Administrativo · 📸 Mantenedores (listado, crear, modificar, eliminar, búsqueda) ·
📸 Transacciones · 📸 Página 403 al intentar entrar sin permiso

## 6. Evidencia de AWS
📸 Instancia EC2 (estado *running*, IP pública, grupo de seguridad) · 📸 Proyecto ejecutándose en `http://IP_PUBLICA`
(ver `docs/DESPLIEGUE_EC2.md`).

## 7. Evidencia de GitHub
📸 Repositorio (archivos, README, `.gitignore`) · 📸 Historial de commits.

## 8. Evidencia de uso de Inteligencia Artificial
Herramienta: Claude (Anthropic). Completa con tus propios prompts/capturas:

| # | Prompt utilizado | Respuesta obtenida (resumen) | Aplicación en el proyecto |
|---|---|---|---|
| 1 | "Haz una réplica del trabajo del profesor pero agrega los Templates, siguiendo la pauta de la Evaluación Sumativa 3" | Estructura de apps (usuarios, organizacionApp, atencionApp), modelos, vistas y plantillas | Base del proyecto |
| 2 | (Recuperación de contraseña por correo) | Uso de `PasswordResetView` y vistas relacionadas con plantillas propias y SMTP de Gmail | `usuarios/urls.py`, `templates/registration/` |
| 3 | (Por qué falló la BD en EC2 con phpMyAdmin) | phpMyAdmin/WAMP es local; instalar MySQL en la EC2 y usar `.env` | `docs/DESPLIEGUE_EC2.md` |
| 4 | _(agrega los tuyos)_ | | |

## 9. Conclusiones
_(Qué aprendiste, dificultades y cómo las resolviste.)_
