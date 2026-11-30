# readyCheck.* methods

Read the ready check of the group leader and answer it. Ready checks are also pushed as [SDK events](events.md#sdk-event-payloads): `readyCheck.started`, `readyCheck.expiring`, `readyCheck.answered` and `readyCheck.finished`.

## readyCheck.get

Returns the current ready check.

### Parameters

None.

### Response

| Field | Type | Description |
| --- | --- | --- |
| `pending` | boolean | A ready check is running |
| `initiatorName` | string | Name of the player who started it |
| `player` | object or null | Race, gender and class of that player; see the [Player object](events.md#player-object) |
| `byPlayer` | boolean | You started it, so there is nothing to answer |
| `timeLeftMs` | integer | Milliseconds left to answer, `0` when none is running |
| `answered` | boolean | You already answered it |
| `ready` | boolean or null | Your answer, `null` until you answer |

### Example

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

Answers the ready check like the **Ready** or **Not ready** button of its dialog, calling `ConfirmReadyCheck` in the game, and closes the dialog.

### Parameters

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `ready` | boolean | Yes | `true` for ready, `false` for not ready |

### Response

```json
{"ok": true}
```

### Errors

| Condition | Response |
| --- | --- |
| `ready` is missing or not a boolean | `{"error": "ready must be a boolean"}` |
| The player is not in the world | `{"error": "not in world"}` |
| No ready check is running | `{"error": "no pending ready check"}` |
| You started the ready check | `{"error": "the player started the ready check"}` |
| You already answered it | `{"error": "the ready check is already answered"}` |
| The game rejected the answer | `{"error": "the ready check could not be answered"}` |

!!! note
    A ready check usually lasts 35 seconds. Ten seconds before it ends without an answer, `readyCheck.expiring` is pushed once, so an application can remind the player. A player who does not answer is reported as away by the group leader.
