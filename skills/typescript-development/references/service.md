# Services and Workers

Long-running Node processes: HTTP services, queue consumers, and scheduled jobs. The complete project is `assets/common/` plus `assets/service/`; copy both as [project-setup.md](project-setup.md#bootstrap) describes.

## Toolset

| Need | Tool |
| --- | --- |
| HTTP server | Fastify, unless the project already has a framework |
| Validation of requests, settings, and payloads | Zod |
| Logging | pino, JSON to stderr |
| HTTP load budget | autocannon, in `scripts/load-test.ts` |
| Real databases and brokers in tests | Testcontainers, in `tests/integration/` |

## Structure

| Path in `assets/service/` | Responsibility |
| --- | --- |
| [src/notes/](../assets/service/src/notes/index.ts) | A feature: use cases, ports, and adapters; knows nothing about HTTP |
| [src/api/http-server.ts](../assets/service/src/api/http-server.ts) | `HttpServer`: lifecycle, health endpoint, and the one place errors become responses |
| [src/api/note-routes.ts](../assets/service/src/api/note-routes.ts) | One class per feature: decode the request, call a use case, return the result |
| [src/api/settings.ts](../assets/service/src/api/settings.ts) | `SettingsReader`: environment to a typed `Settings` object |
| [src/shared/logger.ts](../assets/service/src/shared/logger.ts) | `Logger` port; pino satisfies it without an adapter |
| [src/main.ts](../assets/service/src/main.ts) | Reads settings, builds the object graph, starts, waits for a signal, stops |
| [scripts/load-test.ts](../assets/service/scripts/load-test.ts) | Latency, throughput, and error budgets |
| [tests/e2e/service.test.ts](../assets/service/tests/e2e/service.test.ts) | Starts the built service, sends a request, and stops it with SIGTERM |

- **Worker:** the same, with `src/worker/` in place of `api/`. A consumer class takes the queue through a port, handles one message at a time per slot, and finishes the current message on `stop()`. Handlers are idempotent, because brokers redeliver.
- **Scheduled job:** a process that runs once and exits with a code. Schedule it from the platform, not with an in-process timer.

## Rules

- Validate every setting at startup and exit 1 with the names of the bad ones, never their values.
- Decode bodies, parameters, and queue messages from `unknown`. Unknown errors answer 500 with a generic message and are logged once with their cause.
- Give every outgoing call a timeout (`AbortSignal.timeout`), and set body-size and request-time limits on the server.
- Handle SIGTERM and SIGINT: stop accepting work, finish what is in flight, close connections, exit 0.
- Bind to `127.0.0.1` by default. Listening on all interfaces is a setting.
- Document each variable in [.env.example](../assets/service/dot-env.example), and load a local `.env` with `node --env-file-if-exists=.env src/main.ts`; no dotenv package.
