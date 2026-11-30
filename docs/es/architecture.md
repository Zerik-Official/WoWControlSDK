# Arquitectura

WoWControlSDK sigue una arquitectura por capas. Cada capa tiene una responsabilidad definida. El acceso a la memoria del juego se concentra en `core/`, aunque los ayudantes de login en `client/` también leen y escriben algunas direcciones del juego directamente. El protocolo, los servicios de runtime y los hooks se mantienen independientes de las direcciones.

## Componentes

```mermaid
flowchart LR
    app["Aplicación cliente<br/>Python, JavaScript, C#, Rust"]
    injector["WowInjector.exe<br/>inyector independiente"]
    dll["WoWControlSDK.dll<br/>dentro de Wow.exe"]
    wow["World of Warcraft 3.3.5a<br/>build 12340"]

    injector -- "CreateProcess + LoadLibrary" --> wow
    app -- "JSON-RPC 2.0<br/>WowGameCommand" --> dll
    dll -- "respuesta JSON" --> app
    dll -. "eventos delimitados por salto de línea<br/>WowGameEvent" .-> app
    dll <--> wow
```

| Componente | Responsabilidad | Se ejecuta en |
| --- | --- | --- |
| `WowInjector.exe` | Lanza `Wow.exe` suspendido, inyecta la DLL y espera el pipe de comandos | Proceso independiente |
| `WoWControlSDK.dll` | Hooks, acceso a memoria, puente Lua, servidor RPC y pipe de eventos | Proceso `Wow.exe` |
| Aplicación cliente | Envía peticiones JSON-RPC y consume respuestas y eventos | Cualquier proceso o lenguaje |

## Diseño por capas

```mermaid
flowchart TD
    app["Aplicación cliente"]

    subgraph dll["WoWControlSDK.dll"]
        ipc["ipc/<br/>transporte named pipe"]
        rpc["rpc/<br/>protocolo y handlers JSON-RPC"]
        runtime["runtime/<br/>caché de estado, event bus, consola, ventana"]
        hooks["hooks/<br/>Scheduler, hooks de vtable y de Windows"]
        client["client/<br/>wrappers finos del juego"]
        core["core/<br/>wrappers nativos y API"]
        offsets["offsets/<br/>constantes de direcciones"]
    end

    app -- "petición JSON-RPC" --> ipc
    ipc --> rpc
    rpc --> runtime
    rpc --> core
    runtime --> core
    hooks --> core
    client --> core
    core --> offsets
    core --> wow["World of Warcraft 3.3.5a<br/>memoria del juego y Lua VM"]
    hooks --> wow
    wow -. "eventos UI y callbacks de frame" .-> hooks
```

### Responsabilidades de las capas

Todas las capas viven en `src/`. La raíz del repositorio conserva los archivos de compilación, `deps/`, `docs/` y `tools/`.

| Capa | Rol | Acceso a memoria del juego |
| --- | --- | --- |
| `injector/` | Ejecutable independiente que lanza WoW e inyecta la DLL | Ninguno |
| `ipc/` | Transporte named pipe y lectura/escritura de JSON crudo | Ninguno |
| `rpc/` | Parseo, dispatch, handlers y serialización JSON-RPC 2.0 | Ninguno |
| `runtime/` | Caché de estado, event bus, pipe de eventos, consola, captura de logs, lista de reinos y servicio de ventana | Ninguno directo; lee a través de `core/` |
| `hooks/` | Callbacks del scheduler del juego, hooks de vtable, hooks de eventos y CBT de Windows para el arranque oculto y breakpoints por registros de depuración. Nunca se parchea código del juego; el único slot de la tabla de importaciones que se escribe es el que arranca el scheduler, y se restaura tras su primera llamada | Solo a través de `core/` y `offsets/` |
| `core/` | Wrappers nativos, capa API, lecturas y escrituras de memoria, resolvers | Sí. La mayor parte del acceso a memoria está aquí |
| `client/` | Wrappers finos sobre `core/` y el Lua del juego para login, consola y errores | Algunas lecturas y escrituras directas para login y consola (`LoginAPI.cpp`, `ConsoleAPI.cpp`) |
| `offsets/` | Direcciones base y la mayoría de offsets de estructuras como `constexpr uintptr_t` | Solo constantes |

Los routers y handlers RPC nunca leen memoria directamente. Llaman a las APIs de `core/` o leen la caché de `runtime/`, lo que mantiene testeable la capa de protocolo y reemplazable la mayor parte del diseño de memoria.

## Flujo de una petición

```mermaid
sequenceDiagram
    participant App as Aplicación cliente
    participant Pipe as Pipe de comandos
    participant Rpc as rpc/
    participant Core as core/
    participant Game as Memoria del juego / Lua VM

    App->>Pipe: conectar a WowGameCommand
    App->>Pipe: escribir una petición JSON-RPC
    Pipe->>Rpc: dispatch(method, params)
    Rpc->>Core: llamar a la API del dominio
    Core->>Game: leer o escribir
    Game-->>Core: datos
    Core-->>Rpc: resultado
    Rpc-->>Pipe: respuesta JSON
    Pipe-->>App: escribir respuesta y desconectar
```

1. El cliente se conecta a `\\.\pipe\WowGameCommand`.
2. `ipc/CommandPipe` lee un mensaje de hasta 1 MiB.
3. `rpc/Dispatcher` valida el sobre y enruta la petición al handler registrado.
4. El handler llama a una API de `core/`, lee la caché de `runtime/` o encola trabajo en el hilo del juego.
5. `Dispatcher` envuelve el resultado del handler en una respuesta JSON-RPC.
6. `ipc/CommandPipe` escribe la respuesta, la vacía y desconecta al cliente.

El pipe de comandos atiende **una petición por conexión**. Los clientes deben abrir un handle nuevo para cada petición. El pipe de eventos es la conexión de larga duración.

## Flujo de eventos

```mermaid
sequenceDiagram
    participant Game as WoW
    participant Hooks as hooks/
    participant Bus as EventBus
    participant Cache as StateCache
    participant Pipe as EventPipe
    participant App as Aplicación cliente

    Game->>Hooks: evento UI o callback de frame
    Hooks->>Bus: publicar evento en proceso
    Hooks->>Pipe: enviar evento WoW suscrito
    Cache->>Cache: sondear jugador, mundo y pantalla cada frame
    Cache->>Pipe: enviar client.screenChanged al cambiar de pantalla
    Pipe-->>App: JSON delimitado por saltos de línea
    Note over Pipe: búfer circular de historial
```

1. WoW dispara un evento UI como `PLAYER_LOGIN` o `PLAYER_ENTERING_WORLD`.
2. El frame del puente Lua del SDK lo recibe mediante el propio despacho de eventos del juego.
3. Si el evento está suscrito con `events.subscribe`, se envía a `\\.\pipe\WowGameEvent`.
4. `StateCache` sondea el estado del jugador, el mundo y la pantalla en cada frame.
5. Cuando cambia la pantalla glue, `StateCache` envía `client.screenChanged`.
6. Los hooks de carga envían `loading.startup`, `loading.progress`, `loading.finished` y `loading.cancelled`.

Los eventos también se guardan en un búfer circular que `events.getHistory` puede leer. El pipe de eventos acepta un cliente externo a la vez y escribe un objeto JSON por línea.

## Modelo de hilos

| Hilo | Rol |
| --- | --- |
| Hilo del juego (main/frame) | Ejecuta el bucle de frames de WoW. El SDK se ejecuta en él mediante un handler idle registrado en el scheduler del juego. Los callbacks de hooks y `StateCache::update()` se ejecutan aquí. Las lecturas de memoria ocurren en este hilo. |
| Hilo del pipe RPC | Acepta conexiones del pipe de comandos, lee una petición y la despacha. Bloquea en `ReadFile`. `client.login` pasa a su propio hilo, así que las demás peticiones se atienden mientras un login espera su resultado. |
| Hilo de aceptación del pipe de eventos | Acepta un cliente del pipe de eventos, realiza el saludo de autenticación y después espera a que ese cliente se desconecte. |
| Hilo de escritura del pipe de eventos | Envía los eventos en cola al cliente conectado con `WriteFile`. |
| Hilo de inicialización de la DLL | Se inicia desde `DllMain` e inicializa logging, hooks, motor Lua, runtime y pipes. |
| Ejecución de handlers RPC | Algunos handlers encolan trabajo en el hilo del juego mediante `Hooks::Frame::Execute`; otros bloquean el hilo RPC mientras sondean. |

!!! note
    Todos los métodos `lua.*` se ejecutan en el hilo del juego: el hilo RPC pasa la llamada al siguiente frame y espera su resultado. Las operaciones que cambian estado, como login, logout y entrar al mundo, se encolan en el hilo del juego para evitar condiciones de carrera.

## Aislamiento de offsets

Las direcciones base y la mayoría de los offsets de estructuras se definen como `constexpr uintptr_t` en `offsets/Offsets*.h`, y los archivos fuente las referencian como `Offsets::Namespace::CONSTANT`. Algunos offsets relativos a estructuras y máscaras de bits siguen siendo constantes locales en el código que los usa (por ejemplo `core/api/SummonAPI.cpp`, `core/native/WorldInfo.cpp` y `client/login/LoginAPI.cpp`), así que un cambio de offset no siempre se limita a un archivo.

| Archivo | Contenido |
| --- | --- |
| `OffsetsClient.h` | Estado del cliente, net client y flag de dentro del mundo |
| `OffsetsConsole.h` | Funciones de CVar y lista de líneas de consola |
| `OffsetsFrame.h` | Scheduler del juego y vtables del dispositivo gráfico |
| `OffsetsGroup.h` | Estructuras de grupo y raid |
| `OffsetsLoading.h` | Estado y progreso de la pantalla de carga y tablas `Map` / `LoadingScreens` |
| `OffsetsLogin.h` | Autenticación, logout y lista de personajes |
| `OffsetsLua.h` | Estado de Lua y tabla de eventos |
| `OffsetsMap.h` | Conversión de posición de mapa |
| `OffsetsObjectMgr.h` | Object manager |
| `OffsetsPlayer.h` | Offsets específicos del jugador |
| `OffsetsSocial.h` | Amigos, invocación, LFG, comercio, duelos, campo de batalla, chat y Battle.net |
| `OffsetsUnit.h` | Estructura de unidad, movimiento y auras |

## Sistema de eventos

El sistema tiene dos capas independientes.

**EventBus** (`runtime/events/EventBus.h`) es el bus de publicación y suscripción en proceso. `StateCache` lo usa para emitir eventos como `player.healthChanged` y `world.zoneChanged`. Hoy ningún componente interno se suscribe a esos eventos; el bus queda disponible para uso futuro dentro del proceso.

**EventPipe** (`runtime/events/EventPipe.h`) es el flujo externo en `\\.\pipe\WowGameEvent`. `StateCache` escribe `client.screenChanged`, `LoadingHooks` escribe los eventos de carga, `hooks/DisconnectHooks` escribe `client.disconnected` y `runtime/diagnostics/CrashMonitor` escribe `client.crashed`. Los eventos UI de WoW suscritos y los eventos `lua.*` los escribe `runtime/events/LuaEventBridge`, que los recibe del frame del puente Lua. También entrega los eventos sociales, de comercio, de duelo, de colas y de susurros a `runtime/events/GameEventBridge`, que lee los datos relacionados a través de `core/api/` y escribe los eventos `friends.*`, `group.invite*`, `summon.*`, `lfg.*`, `trade.*`, `duel.*`, `battlefield.*` y `chat.whisperReceived`. El puente Lua engancha las funciones de invitación, invocación, comercio y duelo con `hooksecurefunc`, así que también se informan las respuestas dadas en el juego. El pipe funciona en modo byte y separa los mensajes con un salto de línea.

Los eventos que llegan al pipe se dividen en dos grupos:

| Grupo | Eventos |
| --- | --- |
| Eventos del SDK, enviados automáticamente | `client.screenChanged`, `client.disconnected`, `client.crashed`, `loading.startup`, `loading.progress`, `loading.finished`, `loading.cancelled`, `friends.*`, `group.inviteReceived`, `group.inviteClosed`, `summon.*`, `lfg.*`, `trade.*`, `duel.*`, `battlefield.statusChanged`, `battlefield.ready`, `chat.whisperReceived`, `lua.error`, `lua.script`, `lua.custom`, `lua.hooked`, `lua.dropped`, `lua.blocked` |
| Eventos UI de WoW, enviados tras `events.subscribe` | `PLAYER_LOGIN`, `PLAYER_ENTERING_WORLD`, `UNIT_HEALTH`, `ZONE_CHANGED` y cualquier otro evento disparado por `FrameScript_SignalEvent` |

Consulta [cargas útiles de los eventos del SDK](methods/events.md#cargas-utiles-de-los-eventos-del-sdk) para ver cada evento, sus argumentos y el flujo de desconexión.

El historial es un búfer circular de 256 entradas por defecto. `events.getHistory`, `events.clearHistory` y `events.setMaxBuffer` lo gestionan, y las mismas entradas se escriben en el pipe cuando hay un cliente conectado.

## Caché de estado

`runtime/state/StateCache` actualiza el estado del jugador, el mundo y la pantalla una vez por frame. Los dominios `player.*` y `world.*` leen esa caché en lugar de encolar una petición en el hilo del juego, por lo que responden rápido y con el mismo coste independientemente de la carga del juego. Los datos de grupo se leen de las tablas de grupo del cliente en el hilo del juego en cada llamada, así que siempre reflejan los últimos valores enviados por el servidor.
