# Métodos events.*

Permiten suscribirse a eventos de la UI de WoW y leerlos o transmitirlos a través del SDK. El sistema de eventos tiene un búfer circular de historial y un pipe de eventos dedicado en `\\.\pipe\WowGameEvent`.

Los eventos se dividen en dos grupos:

| Grupo | Entrega | Ejemplos |
| --- | --- | --- |
| Eventos de la UI de WoW | Se envían solo después de `events.subscribe` | `PLAYER_LOGIN`, `PLAYER_ENTERING_WORLD`, `UNIT_HEALTH`, `ZONE_CHANGED` |
| Eventos del SDK | Se envían automáticamente | `client.screenChanged`, `client.disconnected`, `client.authChallenge*`, `client.realmList*`, `loading.*`, `friends.*`, `group.invite*`, `summon.*`, `lfg.*`, `trade.*`, `duel.*`, `readyCheck.*`, `battlefield.*`, `chat.whisperReceived`, `lua.*` |

Todo evento que llega al pipe de eventos también se guarda en el búfer de historial.

## events.subscribe

Se suscribe a uno o varios eventos de WoW.

### Parámetros

| Nombre | Tipo | Obligatorio | Descripción |
| --- | --- | --- | --- |
| `events` | array[string] | Sí | Nombres de evento de WoW a los que suscribirse |

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `ok` | boolean | Siempre `true` |
| `subscribed` | integer | Número de nombres procesados |

### Ejemplo

```json
{"jsonrpc": "2.0", "auth": "<session token>", "id": 1, "method": "events.subscribe", "params": {"events": ["PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "UNIT_HEALTH"]}}
```

```json
{"jsonrpc": "2.0", "id": 1, "result": {"ok": true, "subscribed": 3}}
```

!!! note
    Suscribirse a un evento ya suscrito no tiene efecto adicional.

## events.unsubscribe

Cancela la suscripción a uno o varios eventos de WoW.

### Parámetros

| Nombre | Tipo | Obligatorio | Descripción |
| --- | --- | --- | --- |
| `events` | array[string] | Sí | Nombres de evento de WoW cuya suscripción se cancela |

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `ok` | boolean | Siempre `true` |
| `unsubscribed` | integer | Número de nombres procesados |

### Ejemplo

```json
{"jsonrpc": "2.0", "auth": "<session token>", "id": 1, "method": "events.unsubscribe", "params": {"events": ["UNIT_HEALTH"]}}
```

```json
{"jsonrpc": "2.0", "id": 1, "result": {"ok": true, "unsubscribed": 1}}
```

## events.list

Lista los eventos a los que se está suscrito actualmente.

### Parámetros

Ninguno.

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `events` | array[string] | Nombres de los eventos suscritos |

### Ejemplo

```json
{"jsonrpc": "2.0", "auth": "<session token>", "id": 1, "method": "events.list"}
```

```json
{"jsonrpc": "2.0", "id": 1, "result": {"events": ["PLAYER_LOGIN", "PLAYER_ENTERING_WORLD"]}}
```

## events.clear

Elimina todas las suscripciones.

### Parámetros

Ninguno.

### Respuesta

```json
{"ok": true}
```

## events.getHistory

Devuelve una porción del búfer circular de historial.

### Parámetros

| Nombre | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- |
| `offset` | integer | No | `0` | Posición del búfer desde la que empezar |
| `count` | integer | No | `50` | Número de entradas que se devuelven |

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `total` | integer | Entradas que hay actualmente en el búfer |
| `returned` | integer | Entradas devueltas en esta respuesta |
| `offset` | integer | Desplazamiento usado por la petición |
| `entries` | array | Objetos de entrada de evento |

**Campos de entrada:**

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `event` | string | Nombre del evento |
| `args` | any | Argumentos del evento, cuya forma depende de cada evento |
| `time` | integer | Marca de tiempo en milisegundos |

### Ejemplo

```json
{"jsonrpc": "2.0", "auth": "<session token>", "id": 1, "method": "events.getHistory", "params": {"offset": 0, "count": 2}}
```

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "total": 10,
    "returned": 2,
    "offset": 0,
    "entries": [
      {"event": "PLAYER_LOGIN", "args": [], "time": 1712345678000},
      {"event": "client.screenChanged", "args": {"old": 2, "new": 3}, "time": 1712345679000}
    ]
  }
}
```

!!! note
    El búfer es circular y tiene 256 entradas por defecto. Cuando se llena, la entrada más antigua se sobrescribe. Usa `events.setMaxBuffer` para cambiar el tamaño.

## events.clearHistory

Vacía el búfer de historial.

### Parámetros

Ninguno.

### Respuesta

```json
{"ok": true}
```

## events.setMaxBuffer

Define el tamaño máximo del búfer de historial.

### Parámetros

| Nombre | Tipo | Obligatorio | Por defecto | Descripción |
| --- | --- | --- | --- | --- |
| `maxBuffer` | integer | No | `256` | Nuevo tamaño máximo del búfer |

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `ok` | boolean | Siempre `true` |
| `maxBuffer` | integer | Máximo configurado |

!!! note
    Reducir el tamaño recorta de inmediato las entradas más antiguas.

## events.isReady

Comprueba si el sistema de hooks de eventos está inicializado.

### Parámetros

Ninguno.

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `ready` | boolean | Indica si el sistema de hooks está listo |

## Cargas útiles de los eventos del SDK

| Evento | Descripción | Argumentos |
| --- | --- | --- |
| `client.screenChanged` | La pantalla cambió | `{"old", "new", "oldName", "newName"}`; `old` y `new` son `0` desconocida, `1` login, `2` selección de personajes, `3` mundo o `4` creación de personajes, y los nombres son los de las pantallas del juego, como `login`, `charselect`, `charcreate`, `realmwizard` o `world`. Las pantallas sin código, como `realmwizard`, se envían con `0` y su nombre |
| `client.authChallenge`, `client.authChallengeClosed`, `client.realmListOpened`, `client.realmListClosed` | Códigos del login y lista de reinos | Consulta [Pantallas de login](#pantallas-de-login) |
| `client.disconnected` | Se perdió la conexión con el servidor y el cliente vuelve a la pantalla de login | `{"screen", "loggingIn", "kickReason"}`; consulta [Desconexiones](#desconexiones) |
| `loading.startup` | Apareció una pantalla de carga | `{"mapId": <int>, "background": <objeto o null>}` |
| `loading.progress` | Actualización del progreso de carga | `{"progress": <float>}` entre `0.0` y `1.0` |
| `loading.finished` | La carga terminó y se entró en el mundo | `{"mapId": <int>}` |
| `loading.cancelled` | La pantalla de carga se cerró sin entrar en el mundo en 3 segundos | `{"mapId": <int>}` |
| `friends.online` | Un amigo se conectó | [Objeto de amigo](friends.md#friendslist) |
| `friends.offline` | Un amigo se desconectó | [Objeto de amigo](friends.md#friendslist) |
| `friends.statusChanged` | Un amigo conectado se puso o dejó de estar ausente o en no molestar | [Objeto de amigo](friends.md#friendslist) |
| `group.inviteReceived` | Alguien te invitó a un grupo | `{"inviterName", "player"}`; `player` es el [objeto de jugador](#objeto-de-jugador) de quien invita |
| `group.inviteClosed` | La invitación terminó | `{"inviterName", "player", "reason", "roles"}`; `reason` es `"accepted"`, `"declined"`, `"cancelled"` (quien invitó la retiró o caducó) o `"joined"`; `roles` son los [roles](group.md#roles) enviados al aceptar |
| `summon.requested` | Alguien te invoca | [Objeto de invocación](summon.md#summonget) sin `canTeleport` |
| `summon.closed` | La invocación se respondió o se canceló | Objeto de invocación más `reason`: `"accepted"`, `"declined"` o `"cancelled"` |
| `lfg.proposalShown` | El Buscador de mazmorras encontró grupo | [Objeto de propuesta](lfg.md#lfggetproposal) |
| `lfg.proposalUpdated` | Un miembro respondió a la propuesta | Objeto de propuesta |
| `lfg.proposalFailed` | Alguien rechazó o la propuesta caducó | Objeto de propuesta (normalmente `{"exists": false}`) |
| `lfg.proposalSucceeded` | Todos aceptaron | Objeto de propuesta |
| `trade.requested` | Alguien quiere comerciar contigo | `{"requesterName", "player"}`; `player` es el [objeto de jugador](#objeto-de-jugador) de quien lo pide |
| `trade.requestClosed` | La solicitud terminó | `{"requesterName", "player", "reason"}`; `reason` es `"accepted"`, `"declined"`, `"cancelled"` o `"closed"` |
| `trade.opened` | Se abrió la ventana de comercio | [Objeto de comercio](trade.md#tradeget) |
| `trade.updated` | Cambiaron los objetos, el dinero o las aceptaciones | Objeto de comercio más `change`: `"update"`, `"accept"`, `"playerItem"`, `"targetItem"` o `"money"` |
| `trade.closed` | Se cerró la ventana de comercio | `{"bothAccepted": <bool>}`; `true` indica que los dos jugadores habían aceptado, así que lo más probable es que el comercio se completara |
| `duel.requested` | Alguien te retó a un duelo | [Objeto de duelo](duel.md#duelget) |
| `duel.accepted` | Aceptaste el duelo | Objeto de duelo más `reason: "accepted"` |
| `duel.closed` | La solicitud o el duelo terminaron | Objeto de duelo más `reason`: `"declined"`, `"cancelled"`, `"forfeited"` o `"finished"` |
| `duel.boundsChanged` | Saliste o volviste a entrar en la zona del duelo | `{"inBounds": <bool>}` |
| `readyCheck.started` | El líder del grupo inició una comprobación de listos | [Objeto de comprobación](readycheck.md#readycheckget); `byPlayer` es `true` cuando la iniciaste tú |
| `readyCheck.expiring` | Quedan diez segundos y no has respondido | Objeto de comprobación |
| `readyCheck.answered` | Respondiste, con el launcher o con los botones del juego | Objeto de comprobación con `answered: true` y `ready` |
| `readyCheck.finished` | La comprobación terminó | Objeto de comprobación más `preempted` (otra la sustituyó) y `afk` (`true` cuando terminó sin tu respuesta) |
| `battlefield.statusChanged` | Una cola cambió de estado | [Objeto de cola](battlefield.md#battlefieldgetqueues) más `previousStatusId` |
| `battlefield.ready` | Un campo de batalla o una arena está listo para entrar | Objeto de cola |
| `chat.whisperReceived` | Recibiste un susurro | `{"battleNet", "text", "author", "language", "status", "lineId", "guid", "presenceId", "player", "args"}`; `status` es `"AFK"`, `"DND"`, `"GM"` o vacío, `presenceId` solo tiene valor en susurros de Battle.net, `player` es el [objeto de jugador](#objeto-de-jugador) de quien susurra (`null` en Battle.net) y `args` contiene los argumentos originales del evento |
| `client.crashed` | El juego tuvo un error fatal y va a mostrar su ventana de error | El mismo objeto que [client.getLastCrash](client.md#clientgetlastcrash), log incluido |
| `lua.error` | Un script de Lua lanzó un error | `{"message", "addon", "stack"}`; `addon` se obtiene de la ruta `Interface\AddOns\<Addon>\` del mensaje y es `null` si no la tiene. El mismo mensaje se envía como mucho una vez cada 10 segundos |
| `lua.script` | Un script guardado con [`lua.loadScript`](lua.md#lualoadscript) se ejecutó tras un `/reload` o al cargar el mundo | `{"name", "status", "error", "stack"}`; `status` es `"loaded"` o `"failed"`, y `error` y `stack` solo aparecen cuando falló. Un script que falla se elimina |
| `lua.custom` | Un addon llamó a `SDK.Emit` | `{"name", "addon", "args", "truncated"}`; `args` contiene los [valores convertidos](lua.md#valores) y `truncated` solo aparece cuando un límite los cortó. Consulta [Integración con addons](../addons.md) |
| `lua.hooked` | Se llamó una función vigilada con [`lua.hook`](lua.md#luahook) | `{"function", "args"}`; `function` es la ruta vigilada |
| `lua.dropped` | Los addons emitieron más de 256 eventos en un frame | `{"count": <int>}` con el número de eventos descartados |
| `lua.blocked` | El juego bloqueó una función protegida llamada por el SDK | `{"event", "function"}`; `event` es `ADDON_ACTION_FORBIDDEN` o `ADDON_ACTION_BLOCKED`. Consulta [Taint y modo seguro](lua.md#taint-y-modo-seguro) |

`background` describe la imagen de la pantalla de carga según `LoadingScreens.dbc`, o es `null` cuando el mapa no tiene una propia y se usa la imagen genérica `Interface\Glues\loading`:

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `id` | integer | Id de la fila en `LoadingScreens.dbc` |
| `name` | string | Nombre interno de la pantalla de carga |
| `file` | string | Ruta de la imagen `.blp`, por ejemplo `Interface\Glues\LoadingScreens\LoadScreenNorthrend.blp` |
| `hasWideScreen` | boolean | Si existe una variante `Wide`; el cliente la muestra en resoluciones panorámicas |

### Objeto de jugador

Los eventos sociales describen al otro jugador con un objeto `player`, leído de la caché de nombres del cliente (los datos que hay detrás de `GetPlayerInfoByGUID`), o `null` cuando el jugador todavía no está en la caché. Los eventos que solo traen un nombre, como las invitaciones a grupo y las solicitudes de comercio, buscan ese nombre en la lista de amigos y en el grupo; un jugador que no esté en ninguno de los dos es `null`.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `race` | integer | ID de raza |
| `gender` | integer | `0` masculino, `1` femenino |
| `classId` | integer | ID de clase |

```json
{"race": 11, "gender": 1, "classId": 7}
```

Los eventos sociales, de comercio, de duelo, de colas y de susurros se construyen a partir de los eventos de WoW correspondientes (`PARTY_INVITE_REQUEST`, `CONFIRM_SUMMON`, `LFG_PROPOSAL_SHOW`, `FRIENDLIST_UPDATE`, `TRADE_*`, `DUEL_*`, `READY_CHECK*`, `UPDATE_BATTLEFIELD_STATUS`, `CHAT_MSG_WHISPER`…) sin necesidad de suscribirse a ellos, y sus datos se leen de memoria. También se informan las respuestas dadas con los botones del propio juego, porque el SDK sigue las funciones nativas que hay detrás de esos botones. Los eventos de amigos solo comparan entradas ya conocidas en la misma sesión, así que al iniciar sesión no se informa de cada amigo conectado. Cuando el SDK cierra un diálogo del juego después de responder por ti, el evento de WoW que usa para cerrarlo no se informa como un evento nuevo del SDK.

Los eventos de carga se sondean desde memoria una vez por frame en lugar de engancharse desde Lua, y `loading.progress` se emite como máximo una vez cada 100 milisegundos. Una pantalla de carga solo se informa mientras existe la barra de carga del cliente, por lo que la pantalla que se dibuja y se destruye en el mismo frame al salir a la lista de personajes no genera eventos.

### Pantallas de login

| Evento | Cuándo | Argumentos |
| --- | --- | --- |
| `client.authChallenge` | El servidor pide un código durante el login y el juego abre su diálogo | `{"type"}`, `type` es `token`, `pin` o `matrix`. Un `pin` trae también `minDigits` y `maxDigits` |
| `client.authChallengeClosed` | El diálogo se cerró, porque se envió un código, se canceló el login o el servidor dejó de esperar | `{"type"}` |
| `client.realmListOpened` | Se abrió la ventana de la lista de reinos, después del login o con **Cambiar reino** | `{"realms": [...]}` con los objetos de [`client.getRealms`](client.md#clientgetrealms). Puede venir vacía mientras el servidor aún envía la lista |
| `client.realmListClosed` | Se cerró la ventana de la lista de reinos | `{}` |

Responde a un código con [`client.submitAuthCode`](client.md#clientsubmitauthcode), o cancela el login con [`client.cancelAuth`](client.md#clientcancelauth):

```json
{"event": "client.authChallenge", "args": {"type": "token"}, "time": 1712345670000}
```

La pantalla de creación de personajes se informa con `client.screenChanged`, con el código `4` y el nombre `charcreate`.

### Desconexiones

`client.disconnected` se envía cuando el cliente pierde la conexión con el servidor sin haberla cerrado él: se cayó la conexión a internet, el servidor se cerró o el servidor expulsó al personaje. El SDK sigue el handler nativo que devuelve el cliente a la pantalla de login (`CGlueMgr::NetDisconnectHandler`), así que el evento llega antes de que el juego muestre su diálogo "Has sido desconectado del servidor". Salir del mundo o cerrar el juego no lo envían.

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `screen` | integer | Pantalla en la que se perdió la conexión, con los códigos de `client.screenChanged`. `3` significa que el personaje estaba en el mundo |
| `loggingIn` | boolean | `true` cuando la conexión se perdió mientras el cliente todavía iniciaba sesión. En ese caso el juego muestra el error del login en lugar del diálogo de desconexión |
| `kickReason` | integer | Código del último aviso de expulsión que envió el servidor (opcode `0x3C5`), que el juego pasa a `DISCONNECTED_FROM_SERVER`. `0` cuando el servidor no envió ninguno; con `4` el juego muestra el diálogo de control parental |

```json
{"event": "client.disconnected", "args": {"screen": 3, "loggingIn": false, "kickReason": 0}, "time": 1712345690000}
```

## Transmisión de eventos en vivo

Conéctate a `\\.\pipe\WowGameEvent` para recibir eventos como JSON delimitado por saltos de línea. El pipe acepta un cliente a la vez y permanece abierto hasta que el cliente se desconecta. Envía primero el saludo de autenticación; el SDK responde con `auth.ok` o `auth.failed` (consulta [autenticación](../protocol.md#autenticacion)). Con `--no-auth` no hace falta el saludo.

```python
import json

import win32file

pipe = win32file.CreateFile(
    r"\\.\pipe\WowGameEvent",
    win32file.GENERIC_READ | win32file.GENERIC_WRITE,
    0,
    None,
    win32file.OPEN_EXISTING,
    0,
    None,
)

try:
    win32file.WriteFile(pipe, (json.dumps({"auth": TOKEN}) + "\n").encode("utf-8"))
    buffer = ""
    while True:
        _, data = win32file.ReadFile(pipe, 65536)
        buffer += data.decode("utf-8", errors="replace")
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            if line.strip():
                print(json.loads(line))
finally:
    win32file.CloseHandle(pipe)
```

El [cliente de escritorio](../operations/cli.md) muestra la misma secuencia en su pestaña **Events**.
