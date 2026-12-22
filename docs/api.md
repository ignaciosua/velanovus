# HTTP API

Velanovus listens on `127.0.0.1:<port>` (default `8090`), and on your home network only if you turn on
[phone at home](privacy.md#from-your-phone-at-home-only-if-you-turn-it-on). There are two APIs:

1. **The compatible API**, `/api/v1`, for your own programs. It speaks the OpenAI
   `chat/completions` format and needs a key.
2. **The app's own API**, `/v1`, which the web page uses. Paths and fields are in Spanish and may
   change between versions.

## The compatible API

Create a key in the app: menu → *Your data* → *API for developers*. Then:

```bash
curl http://127.0.0.1:8090/api/v1/chat/completions \
  -H "Authorization: Bearer $VELANOVUS_KEY" -H "Content-Type: application/json" \
  -d '{"model":"velanovus","messages":[{"role":"user","content":"What is 15% of 840?"}]}'
```

- Models: `velanovus` and `velanovus-razona`. Both now reason before answering, with the settings Prism ML recommends for Bonsai.
  `GET /api/v1/models` lists them.
- `"stream": true` streams the answer. Send the earlier messages in `messages` to continue a conversation.
- Files go inside the message in base64 (`image_url`, `input_audio`, `file`), up to 48 MB per request.
  Internet addresses are not accepted.
- Files it creates come as links in the field `velanovus.archivos`. The links work for 30 days.
- Limits per key: 6 requests per minute, 1,000 per day, one at a time. Over the limit: `429` with `Retry-After`.
- `tools` and `functions` are ignored: Velanovus uses its own experts.

The running app has the full guide, with examples, at `http://127.0.0.1:8090/api-en.html`.

## The app's own API

Errors are JSON, `{"error":"…"}`, with a 4xx or 5xx status.

**Session.** `POST /v1/sesion` sets the cookie `cliente` (`HttpOnly`, `SameSite=Strict`, signed).
Every other call needs it. Each session sees only its own data.

```bash
curl -c jar -b jar -X POST http://127.0.0.1:8090/v1/sesion
curl -N -b jar -H 'Content-Type: application/json' \
  -d '{"mensaje":"Write a short sentence about rain.","idioma":"en"}' http://127.0.0.1:8090/v1/chat
```

| Method and path | What it does |
|---|---|
| `GET /v1/salud` | `{"chat","trabajador","expertos","version"}`. `200` when the chat and, if installed, the experts answer; `503` otherwise. Needs no session |
| `POST /v1/chat` | Sends a message: `{"mensaje","conversacion","idioma","razonar","notas","tutor"}`; only `mensaje` is required. It reasons unless you send `"razonar": false`. Use `multipart/form-data` with `archivo` parts to attach files. Answers with a stream |
| `GET /v1/conversaciones`, `GET` / `DELETE /v1/conversaciones/{id}` | List, read and delete conversations |
| `POST /v1/conversaciones/{id}/detener` | Stops the answer being written |
| `GET /v1/expertos` | The experts installed |
| `POST /v1/tareas`, `GET /v1/tareas/{id}`, `GET /v1/tareas/{id}/eventos` | Runs a request with the experts, outside a conversation |
| `GET /v1/archivos/{session}/{path}` | Downloads a file of the session |
| `GET` / `POST /v1/notas`, `PUT` / `DELETE /v1/notas/{id}` | Notes: `{"titulo","texto","fija"}`, up to 20,000 characters |
| `GET` / `POST /v1/programadas`, `DELETE /v1/programadas/{id}` | Scheduled tasks: `POST {"texto": "cada mañana a las 7 resume las noticias", "idioma"}` returns `{programada: {id, pedido, hora}}`, or 422 if the text is not a scheduled task. `dias` has the weekdays (0 is Sunday) and `horas` the interval, for «every Monday…» and «every 2 hours…»; with `carpeta` it is an assignment of the folder agent. At that time the request runs as a chat message in a new conversation and a desktop notification (`notify-send`) says it is done. Not from the public site |
| `GET` / `POST` / `DELETE /v1/memoria`, `DELETE /v1/memoria/{n}` | Memory. `POST {"activa":true}` turns it on; it starts off |
| `POST /v1/voz`, `POST /v1/habla` | Speech to text (a WAV body, up to 4 minutes) and text to speech (`{"texto","voz","velocidad"}`) |
| `POST /v1/documento` | Makes a `docx`, `pdf`, `xlsx` or `pptx` from `{"texto","formato"}` |
| `POST /v1/compartir`, `DELETE /v1/compartir/{id}`, `GET /c/{id}` | Creates, removes and opens a link to one answer or a whole conversation |
| `POST /v1/sesion/codigo`, `POST /v1/sesion/canjea` | A one-use code, valid for 10 minutes, to open the same session in another browser |
| `GET` / `POST` / `DELETE /v1/llave` | Shows, creates or revokes the key of the compatible API |
| `GET` / `DELETE /v1/mis-datos` | Downloads or deletes everything in this session |
| `GET` / `POST /v1/agente`, `POST /v1/agente/responde`, `POST /v1/agente/deshacer`, `GET /v1/agente/encargo?sesion=…&desde=N`, `POST /v1/agente/detener`, `GET` / `DELETE /v1/agente/lecciones?carpeta=…`, `GET /v1/agente/explora`, `POST /v1/agente/carpeta`, `GET /v1/agente/sesiones?carpeta=…[&id=…]` | The folder agent ([agent.md](agent.md)): only from this computer, and only from the Velanovus page or a client that sends no `Origin` (such as `velanovus agente`). `POST /v1/agente` takes `sesion` (empty = new) and its `fin` event returns it |

**Chat stream.** Server-sent events. The main ones:

| Event | Meaning |
|---|---|
| `conversacion` | `{"id"}` of the conversation; comes first |
| `estado` | What it is doing |
| `token` | A piece of the answer |
| `resultado` | What the experts returned |
| `archivos` | Files of the conversation |
| `error` | `{"error"}`. **The HTTP status is still `200`: an answer with this event failed** |
| `fin` | The end |

## Protection

- The `Host` header must be `127.0.0.1`, `localhost` or a name you allowed; anything else gets `421`.
  This stops a website from reaching the app through your browser (DNS rebinding).
- Request rates are limited per minute, for example 20 messages.
- Files people upload or the model creates are served in a sandbox and cannot run scripts in the app.
