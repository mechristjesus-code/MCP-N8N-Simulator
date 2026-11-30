# Local worker lifecycle and execution dashboard

This milestone adds cooperative worker control for the simulator's offline execution mode.

## Start the dashboard

From the repository root:

```bash
python -m engine.worker_server --host 127.0.0.1 --port 8766
```

Open `http://127.0.0.1:8766/` on the same device. Paste the one-time control token printed in the terminal. Keep it private. The dashboard has no external assets or telemetry.

## Worker behavior

- Starts canonical workflows using the pinned v0.9 simulation primitives.
- Executes one node at a time and checks pause/cancel requests at node boundaries.
- Persists a private checkpoint before a node starts and after each completed node.
- Supports explicit pause, resume, and cancel actions.
- Exposes a local execution list, state, checkpoint summary, and node trace.
- Uses optimistic journal transitions and atomic checkpoint replacement.
- Rejects likely secret-bearing workflow/input fields before persisting them.
- Restricts the dashboard API to loopback, requires a random control token for mutations, rejects cross-origin mutation requests, and serves only three static assets.

## Restart and recovery

A process restart does not auto-resume workflows. Run the dashboard again and use **Mark stale workers interrupted**. This records stale running executions as interrupted. Then select **Resume from checkpoint** for an individual execution. The worker resumes from the last durable node boundary. If a process died while a node was in flight, that node may be replayed once.

This replay rule is safe only because the current worker exposes deterministic offline simulation nodes. Do not add live network, shell, MCP, or other external side effects to this worker without an idempotency design and a separate security review.

## State semantics

- Pause is cooperative and takes effect between node executions.
- Resume clears a live worker's pause signal or starts a new worker from a paused/interrupted checkpoint.
- Cancel is cooperative and takes effect between node executions. It does not forcibly terminate the Python process.
- Checkpoint files and the lifecycle journal are local private metadata; both are stored with restrictive file permissions.
- Checkpoints include workflow and simulated node output data. Treat the local storage directory as private application data.

## Validation

```bash
python -m unittest tests.test_worker_runtime -v
python -m unittest tests.test_worker_server -v
```

This is a local simulation worker, not a production distributed queue or n8n-equivalent runtime. Concurrency limits, multi-process worker leases, encrypted checkpoint storage, and live integrations remain future work.
