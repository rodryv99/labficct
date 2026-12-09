# Contexto del proyecto: Laboratorios FICCT (labficct)

> Documento para continuar el trabajo en un chat nuevo. Resume qué es el proyecto, cómo está armado, qué se construyó, qué decisiones se tomaron y cómo quiere trabajar el dueño.
> Actualizado: 14/11/2026.

---

## 0. Instrucciones para Claude (léelas primero)

**Cómo quiere trabajar el usuario:**
- **Idioma:** español latinoamericano, tuteo.
  - Textos de la interfaz: cortos y amables.
  - Comentarios del código: en español.
  - Nombres en el código: en español (`laboratorio`, `guardar_reserva`, `EntradaBitacora`…).
- **Entrega:** solo los archivos que cambian, en un **.zip con la misma estructura de carpetas** (`backend/...`, `frontend/src/...`, `mobile/lib/...`).
  - El usuario lo descomprime dentro de la carpeta `labficct` y acepta reemplazar.
  - No regeneres el proyecto entero.
- **Al terminar, dile siempre qué hacer.** Lo más común:
  - con migraciones: detener Docker con `Ctrl + C` y volver a ejecutar `docker compose up` (aplica las migraciones solo);
  - si cambian permisos: cerrar sesión y volver a entrar;
  - si hay un paquete nuevo en la app: `flutter pub add <paquete>`;
  - pedirle que ejecute `docker compose exec backend pytest` y `flutter analyze`, y que pegue el resultado si algo falla.
- **Nivel:** usa Windows con PowerShell. Sigue bien instrucciones paso a paso, pero no es experto en Docker ni en Flutter: dale los comandos exactos y en qué carpeta ejecutarlos.
- **Cuándo preguntar:** ante algo ambiguo y caro de rehacer, pregunta antes con opciones concretas (una recomendada). Lo pequeño y claro, hazlo directamente.
- **Formato de la respuesta final:** qué hay, decisiones que tomaste, cómo aplicarlo y qué no pudiste probar.

**Limitaciones del entorno de trabajo** (al menos en el chat anterior):
- No había red a PyPI, npm ni pub.dev: no se pudo instalar Django ni Flutter ni los `node_modules`.
- Por eso nada se ejecutó de verdad. Se compensó así:
  - backend: `ruff` y `py_compile`;
  - web: `tsc` con tipos simulados (*stubs*) de React, Fluent y TanStack;
  - partes sueltas en Python puro: por ejemplo el dibujo de las exportaciones con Pillow;
  - todo el código nuevo: una **revisión independiente**, con un subagente que lee el código como si fuera un compilador y corrige errores.
- Configuración de ruff del proyecto, en `backend/pyproject.toml`:
  - `line-length = 110` y `target-version = "py313"`;
  - `select = ["E","F","I","B","UP","DJ"]` e `ignore = ["B904","E501"]`;
  - se excluyen las migraciones.
- Las migraciones se escriben **a mano**, tienen que coincidir exactamente con los modelos y se revisan con cuidado.

**Si no tienes el código completo, pídelo.** El zip `labficct-fase2.zip` (137 archivos) **no** es el proyecto completo: solo trae lo que cambió en la fase 2. Pídele al usuario que, en la carpeta `labficct`, ejecute:
```
Compress-Archive -Path backend, frontend\src, mobile\lib, docker-compose.yml, README.md -DestinationPath labficct-codigo.zip
```
Además, que agregue `mobile\pubspec.yaml`, `frontend\package.json` y `backend\requirements` si se van a tocar dependencias.

---

## 1. Qué es

Plataforma **web + app móvil** para gestionar los laboratorios de cómputo de la **FICCT (UAGRM, Santa Cruz, Bolivia)**. La zona horaria es `America/La_Paz`.

Se inspira en **OrganiLab**, una idea previa del usuario: una app Flutter para dibujar la distribución de las salas y hacer bitácoras pintando los equipos. El usuario tiene `OrganiLab.docx`, `OrganiLab_3.pdf` y un "archivo de arquitectura", y se los pasará al chat nuevo.

**Roles:**
- **Superadmin:** tiene todos los permisos y se crea con `crear_superadmin`.
- **Admin:** el jefe de laboratorios.
- **Auxiliar.**
- **Docente.**
- **Administrativo.**

## 2. Stack y estructura

| Carpeta | Qué es |
|---|---|
| `backend/` | Django 5.2 + DRF + PostgreSQL 18 (extensión `btree_gist`) + Redis + Celery (worker con `--beat`) |
| `frontend/` | React 19 + TypeScript + Vite 7 + Fluent UI v9 (`@fluentui/react-components` ^9.72, `@fluentui/react-icons`) + TanStack Query v5 + react-router v7 + axios + date-fns |
| `mobile/` | Flutter 3.35 / Dart 3.9 + Riverpod 3 + go_router + dio + flutter_secure_storage + image_picker + intl (+ `share_plus`, que el usuario agrega con `flutter pub add share_plus`) |
| `infra/` | Script inicial de PostgreSQL |
| `docker-compose.yml` | Servicios `db`, `redis`, `backend` (ejecuta `migrate` y luego `runserver`, con `./backend` montado) y `worker` (Celery `--beat`) |

**Configuración (`.env`):**
- `backend/.env` define:
  - rutas: `API_PREFIX=api/v1/`, `WS_PREFIX`, `ADMIN_URL=panel-django/`;
  - base de datos y Redis: `POSTGRES_*`, `REDIS_URL`, `CELERY_BROKER_URL`;
  - acceso: `DJANGO_ALLOWED_HOSTS`, `CORS_*`;
  - claves y avisos: `FIELD_ENCRYPTION_KEY` (cifra las credenciales) y `AVISO_ALISTAR_MINUTOS` (por defecto 15).
- `frontend/.env`: `VITE_API_BASE_URL`.
- `mobile/env/dev.env`: `API_BASE_URL`. En el emulador de Android la PC es `10.0.2.2`.

**Uso diario:**

| Qué | Carpeta | Comando |
|---|---|---|
| Base de datos, API y avisos | `labficct` | `docker compose up` |
| Web | `labficct/frontend` | `npm run dev` (http://localhost:5173) |
| App | `labficct/mobile` | `flutter run --dart-define-from-file=env/dev.env` |

**Otros comandos:**
- Datos de ejemplo: `docker compose exec backend python manage.py cargar_demo`. Se puede ejecutar varias veces sin duplicar nada.
- Usuarios de ejemplo (contraseña `Ficct2026!`): `jefe@`, `ana.rojas@`, `mario.justiniano@` y `patricia.vargas@demo.ficct.edu.bo`.
- Pruebas: `docker compose exec backend pytest`.
- Avisos al instante: `docker compose exec backend python manage.py enviar_avisos`.
- Documentación de la API (solo con DEBUG): `/api/v1/docs/`.

## 3. Convenciones del código

### Backend (`backend/apps/<app>/`)
- **Archivos de cada app:** `models.py`, `serializers.py`, `services.py` (reglas de negocio, con `@transaction.atomic`), `selectors.py` (consultas complejas), `views.py`, `urls.py` (SimpleRouter), `tests/test_<app>.py` y `migrations/`.
- **Modelo base:** `ModeloBase` (`apps/core/models.py`), con `creado_en`, `actualizado_en`, `creado_por` y `actualizado_por`. `AuditoriaMixin` los llena.
- **Permisos:** `apps/core/permisos.py` tiene la **MATRIZ**, que es el único lugar donde se decide quién puede qué.
  - Las vistas declaran `permission_classes = [TienePermiso]` y `permisos = permisos_crud("x.ver", "x.gestionar", accion_extra="codigo")`.
  - Las claves son el nombre de la acción DRF. Si una acción tiene varios métodos, se puede usar `"accion:metodo"`.
  - Una acción que no está declarada se rechaza.
  - La web y la app leen los permisos del usuario desde `/auth/me/` → `permisos`.
- **Errores:** `apps/core/errores.py`.
  - `ErrorNegocio(mensaje, codigo=, campos=, extra=, status_code=)` (400) y `Conflicto` (409).
  - La respuesta siempre tiene la forma `{"codigo","mensaje","campos"}`.
  - `MENSAJES_RESTRICCION` traduce los errores de la base de datos por nombre de restricción.
- **Pruebas:** pytest-django. Las fixtures están en `backend/conftest.py`: `cliente(usuario)`, `admin_lab`, `auxiliar`, `docente`, `administrativo`, `superadmin`, y `crear_usuario(rol, email)`.

### Web (`frontend/src/`)
- **Rutas de la API:** `api/endpoints.ts` (todas). Los tipos van en `api/tipos.ts` y los mensajes de error en `api/errores.ts` (`mensajeDeError`, `choquesDeError`).
- **Organización:** cada pantalla vive en `features/<funcionalidad>/`, con su `api.ts`, la página, los paneles laterales (`*Panel.tsx` para formularios y `*Detalle.tsx` para el detalle).
- **Componentes compartidos:**
  - `components/formularios/PanelFormulario`: panel lateral con `tamano` small, medium o large;
  - `components/datos/TablaDatos` y `Paginacion`;
  - `components/datos/Etiquetas`: `EtiquetaEstado` con tono exito, aviso, peligro, info, neutro o marca;
  - `components/feedback/*`: `ConfirmarDialogo`, `EstadoVacio`, `EstadoError` y `useNotificar` (exito, error, aviso, info);
  - `components/layout/EncabezadoPagina` y `BarraFiltros`.
- **Íconos:** `components/iconos/iconos.ts`, siempre de ahí. Para agregar uno hay que ponerlo en el `import` **y** en el `export { X as IconoY }`.
- **Utilidades:**
  - `lib/useFormulario` (`f.valores`, `f.set(campo, valor)`, `f.reiniciar`, `f.cambiado`, `f.tomarErroresDelServidor`, `estadoCampo`);
  - `lib/useAccionUrl`, para leer `?id=`, `?nuevo=1` y `?fecha=`;
  - `lib/fechas`, `lib/constantes` y `lib/utiles` (`useDebounce`).
  - Ojo: si hay que cambiar dos campos de `useFormulario` a la vez, es más seguro guardarlos juntos en un solo campo.
- **Sesión:** `app/sesion.tsx` (`useSesion().puede("codigo")`, `ConPermiso`). El menú está en `app/navegacion.ts` y las rutas en `app/router.tsx`. `Ctrl+K` abre la paleta de comandos.
- **Consultas:** las claves de TanStack empiezan con el nombre del recurso (`["reservas", …]`) y se invalidan después de cada mutación.

### App (`mobile/lib/`)
- **Núcleo:**
  - `core/network/endpoints.dart` y `repositorio.dart`: todas las llamadas, que devuelven modelos;
  - `api_cliente.dart`: `mensajeDeError`, `erroresDeCampos` y `choquesDeError`;
  - `core/modelos/modelos.dart`: modelos escritos a mano con `fromJson`, y los helpers `_texto`, `_entero`, `_momento` y `resultados()`;
  - `core/datos/proveedores.dart`: FutureProviders vía `_repo(ref)`;
  - `core/auth/sesion.dart`: `sesionProvider` y `usuario.puede(...)`.
- **Navegación:** `core/router/router.dart`.
  - `pestanasDe(usuario)` define las pestañas inferiores de cada rol.
  - Hay un ShellRoute para las pestañas. Las pantallas completas se abren con `context.push`.
- **Widgets compartidos:**
  - `shared/widgets/comunes.dart`: `EstadoVacio`, `EstadoError`, `Etiqueta` + `Tono`, `TituloSeccion`, `avisar`, `pedirTexto`, `fechaHora`…
  - `BotonPerfil` y `BotonNotificaciones` van en el AppBar de cada pestaña.
- **Lints:** `flutter_lints` + `prefer_single_quotes`, `prefer_const_constructors` y `always_declare_return_types`. Siempre `mounted` después de un `await`.

## 4. Funcionalidades

### Fase 1
- **Usuarios:**
  - el Superadmin gestiona a todos; el Admin, a Auxiliares, Docentes y Administrativos;
  - se puede activar, desactivar y restablecer contraseñas;
  - Docente es una ficha propia (`planificacion.Docente`) que puede no tener usuario y se vincula después.
- **Elementos (catálogo):** `TipoElemento` tiene nombre, categoría, `icono` (pc, laptop, proyector, pantalla, …, genérico), imagen, color y prefijo de etiqueta.
- **Laboratorios:**
  - editor de grilla estilo OrganiLab: pintar, borrar, mano y numerar, con deshacer y rehacer;
  - `ElementoLaboratorio` tiene `fila`, `columna`, `tipo`, `etiqueta`, `ip`, `mac`, `codigo_activo`, `especificaciones`, `descripcion` y `estado` (operativo, con_falla, mantenimiento, baja);
  - software instalado;
  - credenciales cifradas, con registro de quién las vio (revelar).
- **Horarios:**
  - clases recurrentes por periodo, con `Horario` por **día** (`dia_semana`);
  - PostgreSQL impide que choquen con una ExclusionConstraint;
  - se puede suspender un día (`ExcepcionHorario`) y clonar los horarios a otro periodo.
- **Reservas:**
  - eventos con bloques (`BloqueReserva`), programas pedidos y apoyo de auxiliares;
  - disponibilidad en vivo mientras se llena el formulario.
- **Pizarra:** calendario por laboratorio, por semana y de las próximas 2 horas.
- **Objetos perdidos:**
  - foto e historial;
  - se entregan con fotos opcionales del CI (anverso y reverso) y de la persona;
  - un registro se anula pero **nunca se borra**: lo impiden la API y un trigger.

### Cambios posteriores (zips "reservas-horarios" y "auxiliar")
- **Reservas que chocan:**
  - Ya no se bloquean: se guardan como **"Por aprobar"** (`estado=pendiente`, bloques con `activo=False`) y no ocupan el laboratorio.
  - El Admin aprueba con el permiso `reservas.aprobar`. Al aprobar, la reserva tiene prioridad: las clases que chocan se suspenden ese día (`ExcepcionHorario.reserva`) y se listan para avisar al docente.
  - Si la reserva se cancela o cambia de horario, la clase vuelve. Si otra reserva confirmada sigue en ese horario, la suspensión pasa a esa otra.
  - No se puede reanudar a mano una clase si hay una reserva confirmada encima.
  - **Decisión:** si choca con **otra reserva confirmada**, no se aprueba hasta que el admin cancele o mueva una de las dos.
- **Horarios en la tabla:** se muestra **una fila por clase** con sus días ("Lun · Mié · Vie"), agrupando en el cliente. Editar o borrar afecta a todos los días; `POST /horarios/lote/editar/` funciona todo o nada.
- **Pizarra:** la etiqueta de las 07:00 ya no queda tapada.
- **Auxiliar:**
  - ya veía la información del laboratorio, la ficha de los elementos y las credenciales (puede revelarlas);
  - se agregó `laboratorios.software`: edita el software instalado con `PUT /laboratorios/{id}/software/` y agrega programas al catálogo;
  - la ficha de solo lectura muestra "Sin registrar" en los campos vacíos.

### Fase 2 (zip `labficct-fase2.zip`)
Respuestas del usuario sobre cómo hacerla:
- notificaciones: **campana en web y app que consulta cada ~20 s**, sin push ni WebSocket;
- plataformas: **web completa y en la app lo diario**;
- avisos de clase/reserva: **automáticos + botón manual**;
- preferencias: **generales, con lista de opciones que edita el Admin**.

Lo que se construyó:
- **Notificaciones** (`apps/notificaciones`):
  - `notificar(destinatarios, tipo, titulo, mensaje, enlace, datos, clave, excepto)`, que no repite avisos con la misma `clave`;
  - API: lista, `resumen`, `leer` y `leer-todas`;
  - la campana está en la barra superior de la web y en todas las pestañas de la app.
- **Avisos de clase/reserva** (`notificaciones/avisos.py`):
  - Celery beat corre cada minuto;
  - avisa **"alistar"** `AVISO_ALISTAR_MINUTOS` antes, con las preferencias del docente, y **"cerrar"** al terminar (salvo que siga otra actividad);
  - se envían solo a los auxiliares, o a los asignados si la reserva tiene;
  - aviso manual: `POST /avisos/aula/` desde la pizarra.
- **Preferencias** (`apps/preferencias`):
  - el Admin edita las opciones (`OpcionPreferencia`: pregunta, `texto_si`, `texto_no`);
  - cada docente responde sí, no o "me da igual", y deja una nota;
  - las preferencias se muestran en la pizarra y en el aviso de alistar.
- **Solicitar asistencia** (`apps/asistencia`):
  - docentes y administrativos piden apoyo; auxiliares y admin atienden;
  - estados: pendiente → en camino (`tomar`) → resuelta, o cancelada;
  - hay notificaciones en cada paso.
- **Bitácora y revisiones periódicas** (`apps/bitacora`):
  - `EntradaBitacora` está ligada al laboratorio, con tipo (instalación, revisión, mantenimiento, incidencia, limpieza, otro), título, descripción, fecha, elementos y `revision`;
  - `RevisionProgramada` se repite cada N días, semanas o meses;
  - cuando una revisión vence, pasa al pizarrón de tareas con un aviso;
  - al marcar esa tarea como hecha se registra en la bitácora y se calcula la próxima fecha.
- **Pizarrón de tareas** (`apps/tareas`):
  - kanban Pendiente / En progreso / Hecha;
  - prioridad, responsables, fecha límite y avances con porcentaje.

**Pestañas de la app por rol:**
- Admin y Auxiliar: Hoy, Tareas, Labs, Reservas y Objetos.
- Docente: Mis clases, Laboratorios, Mis reservas y Asistencia.
- Administrativo: Horarios, Laboratorios y Asistencia.

### Bitácora estilo OrganiLab (último zip, `labficct-bitacora-organilab.zip`)
El pedido del usuario: "como el Gestionar bitácora de OrganiLab, pero ligada al laboratorio".

- **Modelo:** campo nuevo `EntradaBitacora.mapa` (JSONField, opcional; migración `bitacora/0002_entradabitacora_mapa.py`).
- **Lógica:** toda está en `apps/bitacora/mapa.py`.
  - Forma del mapa: `{version, filas, columnas, origen{fila,columna}, celdas[{fila,columna,tipo,tipo_nombre,icono,color,etiqueta,ip,mac,codigo_activo,especificaciones,descripcion,estado}], atributos[{nombre,color}], marcas[{fila,columna,atributo}]}`.
  - Se guarda solo el **rectángulo usado**, como **copia**: si después cambia la grilla, el mapa viejo no cambia.
  - Atributos: de 1 a 8. La paleta automática es `#22A34A, #E5383B, #F2A900, #2F7DE1, #8E44AD, #16A6A6, #E86A17, #7F8C8D` y por defecto vienen *Funciona* (verde) y *Con falla* (rojo).
- **API:**
  - Al guardar se manda `mapa: {atributos, marcas}` (o `null` para quitarlo); el servidor pone la copia de la grilla.
  - `GET /bitacora/plantilla/?laboratorio=` devuelve un mapa vacío.
  - `GET /bitacora/{id}/exportar/?formato=jpg|png|pdf|json` descarga la entrada.
  - `POST /bitacora/importar/` recibe `{archivo, laboratorio?}`; sin laboratorio, lo busca por el código.
- **Exportaciones:** se dibujan con Pillow, usando la fuente DejaVu que viene en `apps/bitacora/fuentes/`. El archivo propio es `.bitacora.json` con `"formato": "labficct-bitacora"`.
- **Web:**
  - `features/bitacora/MapaBitacora.tsx`: pincel, borrador, mano, zoom, atributos editables (cantidad, nombre y color) y doble clic para la ficha de solo lectura;
  - en `EntradaPanel`, el interruptor "Agregar mapa";
  - en `EntradaDetalle`, el mapa de solo lectura y el menú Exportar;
  - en `ListaBitacora`, el botón Importar y la marca "Con mapa".
- **App:**
  - en Labs, cada laboratorio tiene un botón de bitácora (ruta `/laboratorio/:id/bitacora`);
  - las rutas `/bitacora/nueva?lab=`, `/bitacora/:id` y `/bitacora/:id/editar`;
  - el pintado es a pantalla completa (`pintar_mapa_page.dart`): con un dedo se pinta, con dos se hace zoom y con doble toque se ve la ficha;
  - se comparte con `share_plus`;
  - importar solo se puede en la web.

## 5. Matriz de permisos (`apps/core/permisos.py`)

| Código | Roles (el Superadmin tiene todos) |
|---|---|
| usuarios.gestionar | Admin |
| usuarios.opciones | Admin, Auxiliar |
| elementos.ver | todos |
| elementos.catalogo | Admin, Auxiliar |
| elementos.gestionar | Admin |
| laboratorios.ver | todos |
| laboratorios.gestionar | Admin |
| laboratorios.credenciales | Admin, Auxiliar (ver y revelar) |
| laboratorios.software | Admin, Auxiliar |
| software.ver | todos |
| software.gestionar | Admin |
| horarios.ver | todos |
| horarios.gestionar | Admin |
| reservas.ver | Admin, Auxiliar, Docente |
| reservas.gestionar | Admin, Auxiliar |
| reservas.aprobar | Admin |
| pizarra.ver | Admin, Auxiliar |
| objetos.ver / objetos.registrar | Admin, Auxiliar |
| objetos.anular | Admin |
| avisos.enviar | Admin, Auxiliar |
| preferencias.opciones | todos |
| preferencias.propias | Docente |
| preferencias.ver | Admin, Auxiliar |
| preferencias.gestionar | Admin |
| asistencia.ver | todos |
| asistencia.solicitar | Docente, Administrativo |
| asistencia.atender | Admin, Auxiliar |
| bitacora.ver / bitacora.gestionar | Admin, Auxiliar |
| bitacora.editar_todas | Admin (los demás editan solo lo suyo) |
| revisiones.ver / revisiones.realizar | Admin, Auxiliar |
| revisiones.gestionar | Admin |
| tareas.ver / tareas.gestionar | Admin, Auxiliar |
| tareas.eliminar_todas | Admin |

## 6. Rutas de la API (base `/api/v1/`)

- **Generales y sesión:**
  - `salud/`, `configuracion/` (`atencion_inicio`, `atencion_fin`, `franjas`)
  - `auth/login|refresh|logout|me|cambiar-password/`
- **Usuarios:** `usuarios/` (+ `activar`, `desactivar`, `restablecer-password`) y `usuarios/opciones/`
- **Catálogos y laboratorios:**
  - `elementos/`, `software/`
  - `laboratorios/` (+ `{id}/distribucion/`, `{id}/software/`)
  - `credenciales/` (+ `{id}/revelar/`)
- **Planificación:**
  - `periodos/` (+ `clonar-horarios/`), `docentes/`, `materias/`
  - `horarios/` (+ `lote/`, `lote/editar/`, `{id}/suspender/`, `{id}/reanudar/`)
  - `reservas/` (+ `cancelar`, `aprobar`), `agenda/`, `disponibilidad/`
- **Objetos perdidos:** `objetos-perdidos/` (+ `entregar`, `entrega/{ci-anverso|ci-reverso|persona}/`, `anular`)
- **Notificaciones y avisos:** `notificaciones/` (+ `resumen/`, `{id}/leer/`, `leer-todas/`) y `avisos/aula/`
- **Preferencias:** `preferencias/opciones/`, `preferencias/mias/` y `preferencias/docentes/{id}/`
- **Asistencia:** `asistencia/` (+ `tomar`, `resolver`, `cancelar`)
- **Bitácora y revisiones:**
  - `bitacora/` (+ `plantilla/`, `{id}/exportar/`, `importar/`)
  - `revisiones/` (+ `{id}/realizar/`)
- **Tareas:** `tareas/` (+ `{id}/estado/`, `{id}/avances/`)

Los errores siempre tienen la forma `{"codigo","mensaje","campos"}`. Las listas son paginadas (`count`, `results`, con `page_size` ≤ 500).

## 7. Dónde tocar

- **Quién puede qué:** `backend/apps/core/permisos.py`.
- **Rutas de la API:** `frontend/src/api/endpoints.ts` y `mobile/lib/core/network/endpoints.dart`.
- **Colores de la FICCT:** `frontend/src/app/tema.ts` y `mobile/lib/core/theme/tema.dart`.
- **Mensajes de choques:** `backend/apps/core/errores.py` (`MENSAJES_RESTRICCION`).
- **Avisos automáticos:** `notificaciones/avisos.py`. Cada cuánto corren: `CELERY_BEAT_SCHEDULE` en `config/settings/base.py`.
- **Mapa y exportaciones de la bitácora:** `backend/apps/bitacora/mapa.py`.

## 8. Pendientes y cosas a vigilar

- **Sin verificar en la máquina del usuario:**
  - `pytest` de la fase 2 y de la bitácora OrganiLab;
  - `flutter analyze`;
  - `npm run build`.
  - Si el usuario pega errores, corregirlos primero.
- **Posible error de tipos en la web:** en `HorarioPanel`, `VistaProximas` y `ElementosPage` se usa `borderColor` en makeStyles, y algunas versiones de griffel lo tipan como `never`. `npm run dev` funciona igual, pero `npm run build` podría fallar.
- **Mensajes al exportar:** si una exportación de bitácora falla, la web y la app muestran un mensaje genérico, porque la respuesta llega como blob o bytes y no se lee el JSON del error.
- **iPad:** `share_plus` podría necesitar `sharePositionOrigin`.
- **Pantallas que solo están en la web:**
  - revisiones periódicas;
  - importar un archivo de bitácora;
  - editar la grilla del laboratorio.
- **Rendimiento:** el listado de la bitácora devuelve el `mapa` completo de cada entrada. Si pesa, se puede devolver solo `tiene_mapa` en la lista.
- **Lo que el usuario pidió explícitamente y está hecho:** las preferencias, la asistencia, los avisos de clase/reserva, la bitácora (normal y estilo OrganiLab), las revisiones periódicas y el pizarrón de tareas.
