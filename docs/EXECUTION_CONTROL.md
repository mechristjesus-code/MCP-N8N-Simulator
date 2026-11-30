# Local Execution Control Journal (v1.0 groundwork)

The execution control journal is a private, local state registry for offline simulation lifecycle metadata. It is intentionally separate from the preserved v0.9 execution-history JSONL file.

## CLI

```bash
python -m engine.execution_cli --help
python -m engine.execution_cli create --workflow-id example-flow
python -m engine.execution_cli list --limit 20
python -m engine.execution_cli transition EXECUTION_ID --to running --expected-version 1
python -m engine.execution_cli transition EXECUTION_ID --to paused
python -m engine.execution_cli transition EXECUTION_ID --to running
python -m engine.execution_cli transition EXECUTION_ID --to cancel_requested
python -m engine.execution_cli recover-interrupted
```

The default journal is `storage/execution-control/records.json`. It is local-only and should not be committed. Use `--store PATH` to isolate tests or an alternate local instance.

## State model

- `queued` → `running` or `cancelled`
- `running` → `paused`, `completed`, `failed`, `cancel_requested`, or `interrupted`
- `paused` → `running` or `cancelled`
- `cancel_requested` → `cancelled` or `interrupted`
- `failed` / `interrupted` → `queued` (explicit retry) or `cancelled`
- `completed` / `cancelled` are terminal

Every transition increments a version. Callers can supply `--expected-version` to reject stale updates. State events are timestamped and bounded to the most recent 100 per record. The journal is capped at 500 records and 4 MiB.

## Storage and safety

- Uses a private 0700 directory and 0600 lock/data files.
- Uses an OS file lock and atomic replace with fsync.
- Refuses symlinks, permissive existing directories/files, malformed JSON, oversized journals, invalid transitions, and stale versions.
- Stores only workflow IDs and lifecycle metadata; it does not store workflow definitions, payloads, credentials, or execution outputs.
- `recover-interrupted` explicitly marks records that were still running as `interrupted`; it never automatically resumes them.
- This is a **metadata-only control plane**. Pause, resume, cancel, retry, and recovery update the journal; they do not signal or stop an active worker and do not execute a workflow. Actual worker coordination, checkpoints, and cancellation hooks remain future work.

No live MCP tool, external network, webhook, schedule, shell command, or external side effect is enabled by this journal.
