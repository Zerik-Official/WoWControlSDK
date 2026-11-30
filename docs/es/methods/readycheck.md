# Métodos readyCheck.*

Lee la comprobación de listos del líder del grupo y respóndela. Las comprobaciones también se envían como [eventos del SDK](events.md#cargas-utiles-de-los-eventos-del-sdk): `readyCheck.started`, `readyCheck.expiring`, `readyCheck.answered` y `readyCheck.finished`.

## readyCheck.get

Devuelve la comprobación de listos actual.

### Parámetros

Ninguno.

### Respuesta

| Campo | Tipo | Descripción |
| --- | --- | --- |
| `pending` | boolean | Hay una comprobación en curso |
| `initiatorName` | string | Nombre del jugador que la inició |
| `player` | object o null | Raza, género y clase de ese jugador; consulta el [objeto de jugador](events.md#objeto-de-jugador) |
| `byPlayer` | boolean | La iniciaste tú, así que no hay nada que responder |
| `timeLeftMs` | integer | Milisegundos que quedan para responder, `0` si no hay ninguna |
| `answered` | boolean | Ya la respondiste |
| `ready` | boolean o null | Tu respuesta, `null` hasta que respondas |

### Ejemplo

```json
{"jsonrpc": "2.0", "auth": "<session token>", "id": 1, "method": "readyCheck.get"}
```

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "pending": true,
    "initiatorName": "Jaina",
    "player": {"race": 7, "gender": 1, "classId": 8},
    "byPlayer": false,
    "timeLeftMs": 27450,
    "answered": false,
    "ready": null
  }
}
```

## readyCheck.confirm

Responde a la comprobación como los botones **Listo** o **No listo** de su diálogo, llamando a `ConfirmReadyCheck` en el juego, y cierra el diálogo.

### Parámetros

| Nombre | Tipo | Obligatorio | Descripción |
| --- | --- | --- | --- |
| `ready` | boolean | Sí | `true` para listo, `false` para no listo |

### Respuesta

```json
{"ok": true}
```

### Errores

| Condición | Respuesta |
| --- | --- |
| Falta `ready` o no es un booleano | `{"error": "ready must be a boolean"}` |
| El jugador no está en el mundo | `{"error": "not in world"}` |
| No hay ninguna comprobación en curso | `{"error": "no pending ready check"}` |
| La comprobación la iniciaste tú | `{"error": "the player started the ready check"}` |
| Ya la respondiste | `{"error": "the ready check is already answered"}` |
| El juego no aceptó la respuesta | `{"error": "the ready check could not be answered"}` |

!!! note
    Una comprobación suele durar 35 segundos. Diez segundos antes de que termine sin respuesta se envía una vez `readyCheck.expiring`, para que la aplicación pueda recordárselo al jugador. Quien no responde aparece como ausente para el líder del grupo.
