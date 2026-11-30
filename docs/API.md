# Guía de la API RESTful — SGR La Serena

Evaluación Sumativa 4 · Programación Back End. La API reutiliza los modelos, validaciones, perfiles y permisos de la
aplicación web (Evaluación 3) y los expone en JSON bajo `/api/`.

| Recurso | Ruta | Métodos |
|---|---|---|
| Índice (público) | `/api/` | GET |
| Obtener tokens | `/api/token/` | POST |
| Renovar token | `/api/token/refresh/` | POST |
| Verificar token | `/api/token/verify/` | POST |
| Revocar refresh (logout) | `/api/token/revoke/` | POST |
| Mi perfil | `/api/perfil/` | GET |
| Delegaciones | `/api/delegaciones/` y `/api/delegaciones/{id}/` | GET, POST / GET, PUT, PATCH, DELETE |
| Cargos | `/api/cargos/` y `/api/cargos/{id}/` | ídem |
| Servicios | `/api/servicios/` y `/api/servicios/{id}/` | ídem |
| Funcionarios | `/api/funcionarios/` y `/api/funcionarios/{id}/` | ídem (acepta `multipart/form-data` para la foto) |
| **Atenciones (transacción)** | `/api/atenciones/` y `/api/atenciones/{id}/` | ídem |
| Cambiar estado | `/api/atenciones/{id}/cambiar-estado/` | POST |
| Historial | `/api/atenciones/{id}/seguimientos/` | GET |
| Swagger UI / ReDoc / esquema | `/api/swagger/` · `/api/redoc/` · `/api/schema/` | GET |

Todas las listas están paginadas (`count`, `next`, `previous`, `results`; 10 por página) y admiten `?search=`,
`?ordering=` y `?page=`. Las atenciones además filtran por `q`, `estado`, `delegacion`, `servicio`, `desde` y `hasta`.

## 1. Probar con Swagger (lo que se muestra en la revisión)

1. Abrir `http://IP_PUBLICA/api/swagger/` (en local: `http://127.0.0.1:8000/api/swagger/`).
2. Abrir **Autenticación → POST /api/token/ → Try it out**, ingresar
   `{"username": "admin", "password": "LaSerena2026"}` y **Execute**. La respuesta trae `access`, `refresh` y `rol`.
3. Copiar el valor de `access`, pulsar **Authorize** (arriba a la derecha), pegarlo en *Value* (sin la palabra
   `Bearer`) → **Authorize** → **Close**.
4. Ejecutar cualquier endpoint (por ejemplo `GET /api/funcionarios/`). Sin token responde **401**.
5. Repetir con `supervisor` o `administrativo` para ver los campos sensibles ocultos y los **403**.
6. Para renovar: `POST /api/token/refresh/` con el `refresh`. Para cerrar sesión: `POST /api/token/revoke/`.

## 2. Probar con curl

```bash
# 1) obtener tokens
curl -s -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"LaSerena2026"}'

# 2) usar el access token
curl -s http://127.0.0.1:8000/api/funcionarios/ -H "Authorization: Bearer <ACCESS>"

# 3) crear un cargo
curl -s -X POST http://127.0.0.1:8000/api/cargos/ -H "Authorization: Bearer <ACCESS>" \
     -H "Content-Type: application/json" -d '{"nombre":"Coordinador Territorial"}'

# 4) renovar
curl -s -X POST http://127.0.0.1:8000/api/token/refresh/ -H "Content-Type: application/json" \
     -d '{"refresh":"<REFRESH>"}'
```

PowerShell:
```powershell
$t = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/token/ -ContentType 'application/json' `
     -Body '{"username":"admin","password":"LaSerena2026"}'
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/funcionarios/ -Headers @{Authorization = "Bearer $($t.access)"}
```

## 3. Ejemplo de la transacción

Registrar una atención (`POST /api/atenciones/`, cualquier perfil con permiso `add`):
```json
{
  "fecha": "2026-11-20", "delegacion": 1, "servicio": 1, "funcionario": 2, "prioridad": "MEDIA",
  "vecino_run": "13.579.246-2", "vecino_nombre": "Rosa Elena Campos",
  "vecino_telefono": "+56 9 8765 4321", "vecino_email": "rosa.campos@correo.cl",
  "descripcion": "Consulta por postulación a subsidio habitacional."
}
```
Respuesta **201** (el Administrador ve todo; los otros perfiles no reciben `vecino_run`, `vecino_telefono` ni `vecino_email`):
```json
{
  "id": 6, "folio": "AT-2026-000006", "fecha": "2026-11-20", "delegacion": 1, "delegacion_nombre": "Centro",
  "servicio": 1, "servicio_nombre": "Orientación en subsidios", "funcionario": 2,
  "funcionario_nombre": "Matías Araya Cortés", "prioridad": "MEDIA", "estado": "INGRESADA",
  "estado_nombre": "Ingresada", "vencida": false, "fecha_compromiso": "2026-11-25",
  "vecino_run": "13.579.246-2", "vecino_nombre": "Rosa Elena Campos", "vecino_telefono": "+56 9 8765 4321",
  "vecino_email": "rosa.campos@correo.cl", "descripcion": "Consulta por postulación a subsidio habitacional.",
  "registrado_por": "administrativo", "creado": "2026-11-25T10:15:00-03:00", "actualizado": "2026-11-25T10:15:00-03:00"
}
```
Cambiar el estado (`POST /api/atenciones/6/cambiar-estado/`, solo Administrador y Supervisor):
```json
{"estado_nuevo": "EN_PROCESO", "observacion": "Se contactó al vecino para completar antecedentes."}
```
Flujo de estados: `INGRESADA → EN_PROCESO → RESUELTA | ANULADA` (también `INGRESADA → RESUELTA | ANULADA`).
Resuelta y Anulada son estados finales. Solo se puede modificar (PUT/PATCH) una atención en estado `INGRESADA`.

## 4. Códigos HTTP y formato de error

| Código | Cuándo |
|---|---|
| 200 OK | Consulta, modificación, cambio de estado y eliminación correctos (la eliminación devuelve `{"mensaje": ...}`) |
| 201 Created | Registro creado |
| 400 Bad Request | Datos inválidos (con detalle por campo), JSON mal formado, filtro inválido |
| 401 Unauthorized | Sin token, token vencido/inválido, o usuario/clave incorrectos |
| 403 Forbidden | Token válido pero el perfil no tiene permiso para esa operación |
| 404 Not Found | El registro o la ruta no existe (o no es visible para el perfil: un Administrativo no ve atenciones ajenas) |
| 405 Method Not Allowed | Método no soportado por la ruta |
| 409 Conflict | Eliminar algo con dependientes, transición de estado no permitida, modificar una atención ya en proceso |
| 429 Too Many Requests | Se superó el límite de intentos / peticiones |
| 500 Internal Server Error | Error inesperado (mensaje genérico; el detalle queda solo en el log del servidor) |

Todos los errores tienen la misma forma:
```json
{"codigo": 400, "error": "Bad Request", "mensaje": "Los datos enviados no son válidos.",
 "detalle": {"run": ["RUN inválido: el dígito verificador no corresponde."]}}
```

## 5. Qué ve cada perfil

| Entidad | Administrador | Supervisor / Administrativo (consulta) |
|---|---|---|
| Funcionario | todos los campos | `id, nombre, paterno, materno, nombre_completo, cargo, cargo_nombre, delegacion, delegacion_nombre, foto, activo` — **sin** RUN, sexo, correo, teléfono, fecha de ingreso |
| Atención | todos los campos | todo menos `vecino_run`, `vecino_telefono`, `vecino_email` |
| Delegación, Cargo, Servicio | todos los campos | todos (no tienen datos sensibles) |

Permisos por operación (los mismos de la aplicación web, ver `usuarios/roles.py`):

| Recurso | Administrador | Supervisor | Administrativo |
|---|---|---|---|
| Delegaciones y Cargos | GET POST PUT DELETE | solo GET | sin acceso (403) |
| Servicios y Funcionarios | GET POST PUT DELETE | GET POST PUT (sin DELETE) | solo GET |
| Atenciones | todo, ve todas | GET POST PUT, cambia estado, ve todas | GET POST, solo las suyas |

## 6. Dónde está cada cosa

| Archivo | Contenido |
|---|---|
| `config/settings.py` | `REST_FRAMEWORK`, `SIMPLE_JWT`, `SPECTACULAR_SETTINGS`, límites y endurecimiento |
| `api/serializers.py` | Serializers completos / públicos y validaciones |
| `api/views.py` | ViewSets (CRUD), cambio de estado, historial, perfil, índice |
| `api/autenticacion.py` | Login JWT (con perfil obligatorio), renovar, verificar, revocar |
| `api/permisos.py` | `TienePerfil`, `PermisosDeModelo`, `PuedeCambiarEstado` |
| `api/excepciones.py` | Formato uniforme de errores, 409 por dependencias, 500 seguro |
| `api/throttles.py` | Límite de intentos en `/api/token/` |
| `api/documentacion.py` | Decoradores de Swagger (resúmenes, ejemplos, respuestas) |
| `api/tests.py` | 58 pruebas de la API |
