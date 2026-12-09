# Laboratorios FICCT — Contexto para continuar el proyecto

> Documento de traspaso. Pégalo (o súbelo) al iniciar un chat nuevo para que tenga
> todo el contexto: qué es el proyecto, cómo está hecho, qué se construyó en las
> últimas sesiones, cómo se trabaja y cómo se despliega.
> Última actualización: 16/11/2026.

---

## 1. Qué es

**Laboratorios FICCT** (`labficct`): plataforma para gestionar los laboratorios de
cómputo de la **FICCT – UAGRM** (Santa Cruz, Bolivia). Tiene web (admin) y app móvil.
Proyecto académico, en español, con **tuteo** (nada de "usted").

Repo del usuario (Windows):
`C:\Users\Rodrigo\Documents\GitHub\labficct-fase1\labficct`

Dentro de `labficct\` conviven:

| Carpeta     | Qué es |
|-------------|--------|
| `backend/`  | API Django 5.2 + DRF + PostgreSQL 18 (corre en Docker) |
| `frontend/` | Web React 19 + TypeScript + Vite 7 + Fluent UI 9 (corre fuera de Docker) |
| `mobile/`   | App Flutter 3.35 (Android/iOS), Riverpod 3 + go_router + dio |
| `infra/`    | Script inicial de PostgreSQL (extensión `btree_gist`) |

> Nota sobre el sandbox de Claude: internamente la web vive en `src/` y la app en
> `lib/`, pero **se entregan siempre como `frontend/` y `mobile/`**. El usuario
> descomprime en la raíz `labficct\` y reemplaza.

---

## 2. Stack y versiones

- **Backend:** Python 3.13, Django 5.2, DRF 3.16, SimpleJWT 5.5, drf-spectacular,
  django-filter, django-cors-headers, django-environ, psycopg 3, Pillow, argon2,
  cryptography, Celery 5.5 + Redis. **firebase-admin >= 6.5** (agregado para push).
- **Base de datos:** PostgreSQL 18. **Redis 7** (caché, broker de Celery, throttling).
- **Web:** React 19, TypeScript, Vite 7, Fluent UI 9, react-query, react-router.
- **Móvil:** Flutter 3.35, Riverpod 3, go_router, dio, geolocator, local_auth,
  share_plus. **firebase_core, firebase_messaging, flutter_local_notifications**
  (agregados para push).
- **Infra dev:** Docker Compose (db, redis, backend, worker). Web y app corren
  nativas para recarga en caliente.

---

## 3. Cómo se trabaja con Claude (convenciones importantes)

El chat anterior siguió estas reglas. El nuevo chat debería mantenerlas:

1. **Español, tuteo.** Mensajes y comentarios de código en español.
2. **Una sola entrega por cambio:** todo en **un zip** con la estructura
   `backend/ frontend/ mobile/`; el usuario lo descomprime en `labficct\` y
   reemplaza. Nada de mandar archivos sueltos en varios zips.
3. **Comandos con su ubicación.** Siempre decir **en qué carpeta** se ejecuta cada
   comando (ej. "en `labficct\`", "en `labficct\mobile`"). El usuario lo pidió
   explícitamente.
4. **El sandbox de Claude NO puede correr Django ni Flutter** (no hay red para
   instalar, no hay dispositivos). Solo valida de forma estática (compila Python,
   revisa sintaxis). Por eso **se le pide al usuario que pegue la salida** de
   `docker compose exec backend pytest ...` y `flutter run ...` y, con eso, se
   corrigen errores.
5. **Seguridad de credenciales:** si el usuario pega una cadena de conexión,
   contraseña o clave (p. ej. la URL de PostgreSQL de Render, o el JSON de
   Firebase), **no se repite ni se guarda en archivos entregados**, y se le
   recuerda rotarla/no subirla al repo.
6. **Atribución de commits** (si se generan): terminar los mensajes con las líneas
   `Co-Authored-By: Claude ...` y `Claude-Session: ...` que indique el entorno.

---

## 4. Correr en desarrollo (resumen)

Requisitos: Docker Desktop, Node.js 20.19+ (o 22.12+), Flutter 3.35+.
Los `.env` ya vienen en el repo (hay `.env.example` como plantilla).

**Backend + DB + Redis + worker** — en `labficct\`:
```
docker compose up --build
```
Salud: `http://localhost:8000/api/v1/salud/` → `"estado": "ok"`.
Docs API: `http://localhost:8000/api/v1/docs/`.

Primer uso (en `labficct\`, otra terminal):
```
docker compose exec backend python manage.py crear_superadmin
docker compose exec backend python manage.py cargar_demo
```
Usuarios demo (contraseña `Ficct2026!`): `jefe@demo.ficct.edu.bo` (Admin),
`ana.rojas@demo.ficct.edu.bo` (Auxiliar), `mario.justiniano@demo.ficct.edu.bo`
(Docente), `patricia.vargas@demo.ficct.edu.bo` (Administrativo).
En las pruebas del usuario también existe `auxi1@gmail.com` (auxiliar).

**Web** — en `labficct\frontend`: `npm install` (1ª vez) y `npm run dev` → `http://localhost:5173`.

**App** — en `labficct\mobile`:
```
flutter create . --org bo.edu.uagrm.ficct --project-name labficct --platforms android,ios   # solo 1ª vez
flutter pub get
flutter run --dart-define-from-file=env/dev.env
```
Celular físico: cambiar `10.0.2.2` por la IP de la PC en `mobile/env/dev.env` y
agregar esa IP a `DJANGO_ALLOWED_HOSTS` en `backend/.env`.

Pruebas: en `labficct\` → `docker compose exec backend pytest`.

---

## 5. Arquitectura del backend (patrones que hay que respetar)

- **Apps:** `core, usuarios, laboratorios, planificacion, objetos_perdidos,
  notificaciones, preferencias, asistencia, marcaciones, respaldos, bitacora,
  tareas, inventario`.
- **`apps/core`:**
  - `ModeloBase` (abstracto): `creado_en`, `actualizado_en`, `creado_por`,
    `actualizado_por` (nullable).
  - `ErrorNegocio(mensaje, codigo, campos, extra, status_code)` → lo traduce
    `apps/core/errores.py::manejador_de_errores` (EXCEPTION_HANDLER de DRF). La
    respuesta trae `codigo`, `mensaje`, `campos`, y campos extra al nivel raíz.
  - `apps/core/paginacion.py::Paginacion` (page_size 25, máx 500).
  - `apps/core/permisos.py`: dicts de permisos por rol; `TienePermiso`,
    `permisos_crud`. La web y la app leen los permisos del usuario desde
    `/auth/me/`. **Aquí se agrega/edita quién puede qué.**
  - `apps/core/roles.py::Rol` (SUPERADMIN, ADMIN, AUXILIAR, DOCENTE, ADMINISTRATIVO).
  - `apps/core/hojas.py`: `escribir_xlsx/csv/pdf` para exportaciones.
- **Capa de servicios:** la lógica vive en `services.py` de cada app, con
  `transaction.atomic`. Las vistas (DRF ViewSets/APIView) son delgadas.
- **Migraciones escritas a mano** (estilo consistente con las existentes).
- **Filtros:** `django_filters.FilterSet` por vista.
- **Auth:** JWT (SimpleJWT). La web guarda el refresh en cookie httpOnly
  (`labficct_refresh`); la app lo guarda con secure storage. Access 15 min,
  refresh 7 días, con rotación y blacklist.
- **Settings:** `config/settings/{base,dev,prod,test}.py`. Todo valor variable sale
  del `.env` vía `django-environ`. `base.py` tiene TODO lo común (ver §9).
- **Celery:** broker Redis. Tareas periódicas en `CELERY_BEAT_SCHEDULE` (base.py).
  El servicio `worker` corre con `--beat` (una sola instancia).

## 6. Arquitectura de la web

- react-query para datos; Fluent UI 9 para UI.
- Componentes compartidos: `PanelFormulario`, `TablaDatos`, `ConfirmarDialogo`,
  `useFormulario`.
- Rutas API en `frontend/src/api/endpoints.ts`; base en `frontend/.env`
  (`VITE_API_BASE_URL`).
- Tema/colores en `frontend/src/app/tema.ts`.
- **Detalle importante:** al mandar filtros, **omitir los valores `false`** (no
  enviar banderas apagadas), si no el backend filtra de más.

## 7. Arquitectura de la app (Flutter)

- **Red:** `core/network/api_cliente.dart` (dio + interceptores de auth/refresh),
  `core/network/repositorio.dart` (métodos por endpoint), `core/network/endpoints.dart`.
- **Estado:** Riverpod 3. `core/auth/sesion.dart` (`SesionNotifier`, estados
  anonimo/autenticado/cargando), `core/datos/proveedores.dart` (providers de datos).
- **Modelos:** `core/modelos/modelos.dart` (todos los DTO, con `fromJson`).
- **Ruteo:** `core/router/router.dart` (go_router).
- **Patrones:** `FutureProvider.family` con `record typedefs` para filtros;
  `refrescarX(ProviderContainer)`; `seleccionar()` + `OpcionSeleccion`;
  `Etiqueta`/`Tono` (hay `Tono.peligro`, etc.); widgets comunes en
  `shared/widgets/comunes.dart` (`EstadoVacio`, `EstadoError`, `avisar(context,...)`).
  Errores legibles con `mensajeDeError(e)` (en `api_cliente.dart`).
- **Colisiones de nombres a evitar en Dart** (ya ocurrieron): `_hhmm` ya existe en
  `modelos.dart` (usar otro nombre, p. ej. `_horaCorta`); `diasSemana` ya existe en
  `planificacion_comun.dart`.
- Base de la API en `mobile/env/dev.env` (`API_BASE_URL`); emulador usa `10.0.2.2`.

## 8. Roles y permisos (resumen funcional)

| Función | Admin | Auxiliar | Docente | Administrativo |
|---|---|---|---|---|
| Notificaciones | ✔ | ✔ | ✔ | ✔ |
| Asistencia | atiende | atiende | pide | pide |
| Avisos alistar/cerrar aula | envía a mano | recibe/envía | — | — |
| Bitácora | todo | lo suyo | — | — |
| Revisiones periódicas | programa/realiza | realiza | — | — |
| Pizarrón de tareas | todo | lo suyo | — | — |
| Horarios de trabajo + respaldos | gestiona | — | — | — |
| Marcación de asistencia | ve todo | marca | — | — |

Pestañas de la app: Admin/Auxiliar → Hoy · Tareas · Labs · Reservas · Objetos.
Docente → Mis clases · Laboratorios · Mis reservas · Asistencia.
Administrativo → Horarios · Laboratorios · Asistencia.

---

## 9. Lo que se construyó en estas sesiones (detalle)

### 9.1 Radio mínimo del lugar de asistencia (menor para pruebas en casa)
El mínimo del radio de un "lugar de asistencia" se bajó de 20 m a **2 m** para poder
probar en casa (el GPS tiene error, así que 2 m es poco fiable en la práctica, pero
sirve para demo). Tocó 4 lugares: `backend/apps/marcaciones/models.py`
(`RADIO_MINIMO_M = 2`), su migración `0001_initial` (`MinValueValidator(2)`),
`frontend/src/features/marcaciones/api.ts` (`RADIO_MINIMO_M = 2`) y
`mobile/.../lugar_asistencia_form_page.dart` (`radioMinimoM = 2`).

### 9.2 Horarios de trabajo (como el lugar, se asignan a cada auxiliar)
El Admin crea **horarios de trabajo** y los asigna a cada auxiliar, en web y app.
Modelos en `apps/marcaciones/models.py`:
- `HorarioTrabajo` (nombre, descripcion, activo).
- `BloqueHorario` (horario, `dia` 0=Lunes…6=Domingo, `inicio`, `fin`).
- `AsignacionHorario` (OneToOne `usuario` ↔ `horario`).
Servicios: `horario_de`, `validar_bloques`, `guardar_horario`, `eliminar_horario`,
`asignar_horario`, `horarios_de`; `auxiliares_con_lugar` también devuelve `horario`.
API: `HorarioTrabajoViewSet`, acción `horario` (PUT) en `AuxiliarLugarViewSet`;
rutas en `marcaciones/horarios`. Migración `0002_horarios`.
Web: pestaña **Horarios** en `MarcacionesPage`, columna Horario, panel combinado
lugar+horario. App: pestañas de control de asistencia, formulario de horario.

### 9.3 Respaldos (backups) de la base — solo Admin
App `apps/respaldos`: modelo `Respaldo`, servicios `generar/eliminar/ruta_de/
pg_dump_disponible`. Usa **pg_dump** (SQL plano, `--no-owner --no-privileges`,
`PGPASSWORD`), retención `RESPALDO_MAXIMOS=20`, tarea Celery diaria
`respaldos.automatico` (activable con `RESPALDO_AUTOMATICO`). El `backend/Dockerfile`
instala `postgresql-client-18` desde PGDG como **best-effort** (la imagen se
construye aunque falle; la pantalla de Respaldos avisa si falta pg_dump).
Permisos `respaldos.ver/gestionar` (ADMIN). Web y app tienen su pantalla.

### 9.4 Marcación basada en el horario + retrasos
La entrada/salida se evalúa contra el bloque asignado:
- La **entrada** se puede marcar desde `MARCACION_TOLERANCIA_MIN` (default **15**)
  minutos antes del inicio. Antes de eso se rechaza con código
  `fuera_de_horario_entrada` (el `extra`/raíz trae `turno_inicio`, `turno_fin`,
  `desde`). Si entra tarde, se guarda `retraso_min`.
- La **salida** nunca se bloquea; se guarda `salida_temprana_min` si sale antes del fin.
- Sin horario, o día sin bloque: marcación libre, retraso 0.
- La `Marcacion` guarda un **snapshot** `turno_inicio`/`turno_fin` (no cambia aunque
  luego edites el horario), más `retraso_min` y `salida_temprana_min`.
  Migración `0003_marcacion_turno`.
- Helper clave: `bloque_para(usuario, ahora)` elige el bloque de hoy en curso/próximo.
- Servicios: `tolerancia_min`, `_hhmm`, `_minutos`, `_min_a_hora`.
- **Reportes para el Admin:** ve todas las asistencias y filtra por auxiliar, por
  **solo con retraso** (`con_retraso`), **retraso ≥ X min** (`retraso_min` gte), y en
  el **resumen por auxiliar**: cantidad de retrasos, promedio, máximo y filtro
  **≥ X retrasos** (`min_retrasos`, post-filtro sobre filas agregadas). Las
  exportaciones (xlsx/csv/pdf) incluyen la columna Retraso.
- Tests: `apps/marcaciones/tests/test_horario_marcar.py` (se saltan si corren cerca
  de medianoche, por cómo arman los turnos relativos).

### 9.5 Notificaciones push (FCM) — lo último y más grande
Antes solo existía la **campana** (notificaciones en BD, la web consulta cada ~20 s,
la app también). No había push real (con la app cerrada). Se agregó push por
**Firebase Cloud Messaging**, con estas reglas:

**Push real en estos avisos** (el resto sigue solo en campana):
- Caso 5: nueva solicitud de asistencia → auxiliares.
- Caso 9: reserva por aprobar → Admin/Superadmin.
- Caso 14: te asignaron una tarea → responsables.
- Caso 17: toca revisar un laboratorio → responsable/auxiliares.
- **Recordatorio de turno**: "tu turno empieza a las HH:MM", enviado una vez,
  `RECORDATORIO_TURNO_MINUTOS` (default 15) antes del inicio del bloque. Celery lo
  revisa **cada minuto**.

**Apagar notificaciones** (app → Perfil → Notificaciones):
- interruptor general (`habilitado`);
- **solo durante mi turno** (`solo_en_turno`): solo llega push dentro del horario de
  trabajo (con la tolerancia). Sin horario asignado, no se silencia nada.

**Backend (todo en `apps/notificaciones`):**
- Modelos nuevos: `DispositivoPush` (usuario, token FCM único, plataforma, activo),
  `PreferenciaPush` (OneToOne usuario; `habilitado`, `solo_en_turno`). Se agregó el
  tipo `TURNO` a `TipoNotificacion`. Migración `0002_push`.
- `push.py`: envío por FCM, **degrada solo** si no hay `firebase-admin` o credenciales
  (`push_disponible()` → False y no envía, sin romper nada; igual que pg_dump).
  Funciones: `push_disponible`, `enviar_push_a(ids, titulo, mensaje, enlace, datos,
  tipo)`, `destinatarios_de_push(ids)` (respeta preferencias + "solo en turno" vía
  `_en_turno`), limpieza de tokens muertos.
- `turnos.py`: `recordatorios(ahora)` arma el aviso de turno con clave única por
  usuario/día/bloque (no se repite).
- `services.py`: `notificar(..., push=False)` — al activar `push=True`, tras
  `transaction.on_commit` encola la tarea Celery `notificaciones.push` (con fallback
  síncrono si no hay broker). Helpers: `registrar_dispositivo`, `baja_dispositivo`,
  `preferencia_de`, `guardar_preferencia`.
- `tasks.py`: `enviar_push`, `recordatorio_turno`.
- Endpoints (APIView): `POST/DELETE /notificaciones/dispositivos/` (registrar/baja
  token), `GET/PUT /notificaciones/preferencias/`.
- Call sites con `push=True`: `asistencia/services.py` (caso 5),
  `planificacion/services.py` (caso 9), `tareas/services.py` (casos 14 y 17, vía
  `_avisar(..., push=True)`).
- `settings/base.py`: `PUSH_HABILITADO`, `FCM_CREDENCIALES`,
  `RECORDATORIO_TURNO_MINUTOS`, y beat `recordatorio-turno` (cada 60 s, apagable con
  `RECORDATORIO_TURNO=false`). `requirements/base.txt`: `firebase-admin>=6.5`.
- Test: `apps/notificaciones/tests/test_push.py` (sin Firebase: registro/baja,
  preferencias, filtro, recordatorio de turno).

**App (Flutter):**
- `core/push/servicio_push.dart`: inicializa FCM, pide permiso, obtiene y registra el
  token (y en `onTokenRefresh`), muestra el aviso en primer plano con
  `flutter_local_notifications`, maneja taps (`onMessageOpenedApp`,
  `getInitialMessage`) y baja el token al cerrar sesión. Tolerante a fallos.
  Handler de segundo plano top-level `manejadorPushEnSegundoPlano`.
- `main.dart`: `Firebase.initializeApp()` + registro del handler (en try/catch).
- `app.dart`: `_GanchoPush` conecta el tap con el router (reusa
  `destinoDeNotificacion`).
- `core/auth/sesion.dart`: al autenticar llama `iniciarSesion()` del servicio; al
  cerrar, da de baja el token.
- `core/datos/proveedores.dart`: `servicioPushProvider`, `preferenciasPushProvider`.
- `features/notificaciones/preferencias_push_page.dart`: pantalla de toggles.
- `features/perfil/perfil_sheet.dart`: acceso "Notificaciones".
- `core/router/router.dart`: ruta `/notificaciones/preferencias`.
- Modelo `PreferenciasPush` y endpoints `dispositivosPush`/`preferenciasPush`.
- **La web sigue con la campana**; el push al navegador (service worker) **no** se
  hizo: es un posible paso siguiente.

**Setup de Firebase que hizo (o debe terminar) el usuario:**
1. App Android en Firebase con el `applicationId` exacto (de
   `mobile/android/app/build.gradle.kts`, línea `applicationId`); descargar
   `google-services.json` → `mobile/android/app/`.
2. Plugin google-services: en `android/settings.gradle.kts`
   `id("com.google.gms.google-services") version "4.4.2" apply false`; en
   `android/app/build.gradle.kts` `id("com.google.gms.google-services")`;
   `minSdk >= 23`.
3. `pubspec.yaml`: `firebase_core: ^3.6.0`, `firebase_messaging: ^15.1.3`,
   `flutter_local_notifications: ^18.0.1`; luego `flutter pub get`.
   Permiso `POST_NOTIFICATIONS` en el `AndroidManifest.xml`.
4. **Desugaring** (lo pide flutter_local_notifications): en
   `android/app/build.gradle.kts` → `compileOptions { isCoreLibraryDesugaringEnabled = true; ... }`
   y `dependencies { coreLibraryDesugaring("com.android.tools:desugar_jdk_libs:2.1.4") }`.
5. **Backend:** clave de cuenta de servicio (Firebase → Configuración → Cuentas de
   servicio → Generar nueva clave privada; el lenguaje del fragmento es indiferente,
   el JSON es el mismo). Guardarla en `labficct/secrets/fcm.json`, agregar
   `secrets/` a `.gitignore`, y montarla en `docker-compose.yml` en **backend y
   worker**:
   ```yaml
       environment:
         FCM_CREDENCIALES: /run/secrets/fcm.json
       volumes:
         - ./secrets/fcm.json:/run/secrets/fcm.json:ro
   ```
   Luego `docker compose build backend worker && docker compose up -d`.

**Estado de la prueba (al 16/11):** el teléfono `auxi1@gmail.com` se registró
(`DispositivoPush` activo). Faltaba que `push_disponible()` diera `True` (era
`False` por el volumen/variable; se corrigió el `docker-compose.yml`). Verificación:
```
docker compose exec backend python -c "from apps.notificaciones.push import push_disponible; print(push_disponible())"
```
Prueba de envío (en `labficct\`, app cerrada en el teléfono):
```
docker compose exec backend python manage.py shell
>>> from apps.usuarios.models import Usuario
>>> from apps.notificaciones.push import enviar_push_a
>>> u = Usuario.objects.get(email='auxi1@gmail.com')
>>> print(enviar_push_a([u.pk], titulo='Prueba', mensaje='Hola'))
```
Debe imprimir `1` y sonar. Los teléfonos **TECNO (HiOS)** matan apps en segundo
plano: hay que permitir notificaciones, quitar restricción de batería y habilitar
inicio automático. Emulador: usar uno con Google Play.

---

## 10. Variables de entorno / settings clave (`backend/.env`)

Núcleo: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `API_PREFIX`
(`api/v1/`), `ADMIN_URL`, `FRONTEND_URL`.
Base: `POSTGRES_DB/USER/PASSWORD/HOST/PORT`. Caché/broker: `REDIS_URL`,
`CELERY_BROKER_URL`. CORS/CSRF: `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`.
JWT: `JWT_ACCESS_MINUTES` (15), `JWT_REFRESH_DAYS` (7), `JWT_REFRESH_COOKIE_NAME`.
Cifrado de credenciales de lab: `FIELD_ENCRYPTION_KEY`.
Horario de atención: `ATENCION_INICIO/FIN`, `FRANJAS_HABITUALES`.
Avisos: `AVISO_ALISTAR_MINUTOS` (15). Marcación: `MARCACION_PRECISION_MAXIMA_M`
(150), `MARCACION_TOLERANCIA_MIN` (15). Respaldos: `RESPALDO_DIR`,
`RESPALDO_MAXIMOS` (20), `PG_DUMP_BIN`, `RESPALDO_AUTOMATICO`.
**Push:** `PUSH_HABILITADO` (true), `FCM_CREDENCIALES` (ruta del JSON),
`RECORDATORIO_TURNO_MINUTOS` (15), `RECORDATORIO_TURNO` (true).

`CELERY_BEAT_SCHEDULE` (en `base.py`): `avisos-de-aulas` (60 s),
`revisiones-vencidas` (15 min), `limpiar-notificaciones` (24 h),
`respaldo-automatico` (24 h, condicional), `recordatorio-turno` (60 s, condicional).

---

## 11. Despliegue (estado y lo que falta)

**Estado actual:** el proyecto corre en **Docker Compose para desarrollo**
(`db`, `redis`, `backend` con runserver, `worker` con `celery --beat`). Web y app se
ejecutan nativas. **Producción NO está terminada**: `config/settings/prod.py` es un
esbozo (DEBUG off, cookies seguras, HSTS, proxy SSL header) y
`requirements/prod.txt` ya trae `gunicorn` y `uvicorn`. El Dockerfile hoy instala
`requirements/dev.txt` y arranca `runserver` (hay que cambiarlo para prod).

> En sesiones anteriores el usuario probó una **base PostgreSQL en Render** (pegó una
> cadena de conexión con contraseña; se le dijo que la rotara y no la subiera). No
> hay confirmación de un despliegue completo. Tratar las credenciales reales como
> secretas: nunca en archivos entregados ni en el chat.

**Checklist para desplegar (pendiente de definir el proveedor):**

1. **Settings de producción** (`DJANGO_SETTINGS_MODULE=config.settings.prod`):
   - `DJANGO_DEBUG=false`, `DJANGO_SECRET_KEY` fuerte, `DJANGO_ALLOWED_HOSTS` con el
     dominio real, `CORS_ALLOWED_ORIGINS`/`CSRF_TRUSTED_ORIGINS` con el dominio del
     frontend, `FRONTEND_URL`.
   - `FIELD_ENCRYPTION_KEY` fijo y respaldado (si se pierde, no se descifran las
     credenciales de laboratorio).
2. **Servidor WSGI/ASGI:** servir con `gunicorn config.wsgi` (o uvicorn si se quiere
   ASGI). Cambiar el `CMD` del Dockerfile (o usar otro Dockerfile/stage) e instalar
   `requirements/prod.txt`.
3. **Estáticos:** no hay WhiteNoise instalado. Opciones: agregar WhiteNoise, o servir
   `collectstatic` (`STATIC_ROOT=staticfiles`) tras un proxy/CDN. El panel de Django
   los necesita.
4. **Base de datos gestionada** (Render/railway/Neon/RDS): apuntar
   `POSTGRES_*`/`DATABASE_URL`. Correr `migrate`. **Ojo:** PostgreSQL 18 monta el
   volumen en `/var/lib/postgresql` (no `/data`).
5. **Redis gestionado:** `REDIS_URL` y `CELERY_BROKER_URL`.
6. **Worker de Celery** como proceso aparte (mismo imagen, comando
   `celery -A config worker --beat ...`). **Una sola instancia con --beat.**
7. **Medios y privados:** `MEDIA_ROOT` (fotos de objetos perdidos) y `PRIVADO_ROOT`
   (fotos de CI, sin URL pública) necesitan **almacenamiento persistente** (volumen o
   S3). En hosts efímeros (Render free) se pierden al reiniciar.
8. **Respaldos:** la imagen necesita `postgresql-client-18` (pg_dump). `RESPALDO_DIR`
   debe estar en almacenamiento persistente, o enviarlos a S3.
9. **Push en prod:** montar/inyectar `fcm.json` como **secreto** (no en la imagen) y
   `FCM_CREDENCIALES` apuntando a él, en backend **y** worker.
10. **Web (frontend):** `npm run build` genera estáticos (Vite) → servir en Netlify/
    Vercel/Nginx. Fijar `VITE_API_BASE_URL` al dominio del backend en build.
11. **App (APK de prod):** agregar `<uses-permission android:name="android.permission.INTERNET"/>`
    en `android/app/src/main/AndroidManifest.xml`, compilar con
    `--dart-define-from-file=env/prod.env` (con `API_BASE_URL` del backend público).
    iOS: permisos de cámara/fotos en `Info.plist` (ya documentado en README).

---

## 12. Pendientes y decisiones abiertas

- **Push web (navegador):** no implementado. Sería service worker + FCM web + VAPID.
  Útil para el Admin que usa la web (caso 9).
- **Push: más casos.** Hoy solo 5, 9, 14, 17 y recordatorio de turno. Los estados de
  la solicitud (6/7/8), reserva aprobada/rechazada (10/11), tarea terminada/avance
  (15/16) y verificaciones de inventario (18–21) siguen solo en campana.
- **Nuevos avisos sugeridos** aún no hechos: aviso al Admin cuando un auxiliar llega
  tarde; aviso al Admin si falla un respaldo.
- **Marcación:** decisiones tomadas que se pueden revertir si el usuario quiere:
  la salida **no** se bloquea tras fin+15 (solo se registra salida temprana); sin
  horario asignado se permite marcar libre. No hay registro de ausencias (día con
  turno y sin marcación) ni manejo de turnos que cruzan medianoche.
- **Producción:** completar `prod.py`, Dockerfile de prod, estáticos, almacenamiento
  persistente (ver §11).

## 13. Comandos útiles (todos en `labficct\` salvo que se diga)

```
docker compose up --build                 # levantar todo (dev)
docker compose up -d                       # en segundo plano
docker compose exec backend pytest         # pruebas
docker compose exec backend pytest apps/notificaciones apps/marcaciones
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py crear_superadmin
docker compose exec backend python manage.py cargar_demo
docker compose exec backend python manage.py enviar_avisos     # dispara avisos de aula ya
docker compose logs worker --tail 50       # ver el worker (push, beat)
docker compose ps                          # ver que worker esté Up
```
App (en `labficct\mobile`): `flutter run --dart-define-from-file=env/dev.env`.
Web (en `labficct\frontend`): `npm run dev`.
```
```
