# Scheduled agents you can return to in Herdr

Use the shared [sandboxed-agent-kit](https://github.com/fvw-icm-workspaces/sandboxed-agent-kit), not a copy of its Herdr launcher in each workspace. [MercadoLibre](https://github.com/fvw-icm-workspaces/icm-mercadolibre) is the reference for a daily ICM report and its owner handoff. Workspaces already running the batch kit keep their `computer/`, browser profile, timers and publisher credentials.

## Separate judgment from privileges

1. The workspace's `agent.toml` owns its schedule, model, guarded browser, and publisher. The host runner collects only permitted evidence, strips private data and passes a bounded JSON task to `Worker.ask(task, run_folder)`. It loads `Worker` from `SANDBOX_HERDR_KIT`; the worker output is data. Validate it against the evidence before writing the report. Only after writing the checked output call `report_ready(run_folder)`. Honor `SANDBOX_HERDR_RESUME` and persist the inputs needed to finish an already-submitted task without recreating it or sending twice.
2. The agent gets its own network-disabled Herdr/OMP container. It has only the scoped model relay, a read-only inbox, a writable outbox and its own conversation state. Give it no browser profile, publishing keys, Docker socket or raw checkout. Set `herdr-agent.toml` with `version = 1`, a tested GHCR image digest, the smallest useful `tools`, and a `[workspace]` allowlist of committed ICM files. Use the optional `instructions` override if editorial work and the browser collector have different roles. Keep private and irrelevant files out; the model provider receives what the agent reads. See the [kit configuration](https://github.com/fvw-icm-workspaces/sandboxed-agent-kit#herdr-worker).
3. The credentialed publisher runs a deterministic `[publish] command` against checked read-only results, not a model prompt. Preserve the existing Telegram format and deduplication. Publish the dated artifact to Git; when the message numbers items, use the same IDs in the message and the artifact. The ICM `AGENTS.md` should route a fresh conversation to the artifact and relevant contract. Chat history is convenience, not the only record or authority to act.

## Set up Langfuse during agent onboarding

Use the dedicated **ICM Agents** organization. Create a separate Langfuse project and API key for each agent; never reuse Software Factory or another worker's project. Follow the kit's [local Langfuse setup](https://github.com/fvw-icm-workspaces/sandboxed-agent-kit#local-langfuse) to register each new project with the host exporter. Keep credentials in the private host file, not in the worker or Git. The exporter captures saved prompts, responses, tools, task inputs and results, and usage. Treat access to the project as access to the transcripts.

Before enabling the schedule, verify that a no-send rehearsal appears in that agent's project, with input and output grouped in the expected conversation. If the host exporter, organization, or project is missing, set it up during onboarding.

## Rehearse, then cut over

From the shared kit checkout, with a tested image already available to Docker:

```sh
python3 -B herdr-runtime/check.py --workspace "$repo"
python3 -B herdr-runtime/worker.py --workspace "$repo" start
```

Rehearse the workspace's real adapter with no Telegram send or Git push. Use a separate run directory or fixture if testing on the same date as a scheduled run. Check the generated Telegram output and Git artifacts against the old format. Confirm a fresh conversation can resolve a report reference using the workspace alone. Then, with the owner's authorization and changes on the branch the publisher clones, run `worker.py --workspace "$repo" schedule-on` with the same interpreter and path. This changes the service entrypoint, not the timer calendar. Verify the service and next trigger. `schedule-off` removes the override; it does not disable the underlying timer.

Attach with `docker exec -it NAME-herdr herdr`. The schedule asks the OMP conversation selected in the worker pane, not a new batch model. The container reopens the last selected conversation after restart, including `/new` and `/resume`; do not maintain a manual session pin. Rehearse restart with an isolated worker, and ensure the morning worker is still reachable from the owner's Herdr UI. If the agent waits for input, diagnose the pending run and continue in that pane; do not start a parallel run or resend a report merely to test delivery.
