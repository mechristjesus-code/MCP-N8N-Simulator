"""Cooperative local workflow workers with durable, replay-safe checkpoints.

Workers execute the pinned v0.9 simulation primitives only. No live HTTP, MCP,
shell, or external side effects are available in this worker control plane.
"""
from __future__ import annotations

import copy
import json
import os
import stat
import tempfile
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Callable

from .execution_control import ExecutionJournal, ExecutionJournalError
from .simulator import _load_v09_runtime, _sensitive_paths
from .canonical import validate_canonical

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHECKPOINT_DIR = ROOT / "storage" / "execution-control" / "checkpoints"
MAX_CHECKPOINT_BYTES = 8 * 1024 * 1024
MAX_ACTIVE_WORKERS = 2


class WorkerError(ValueError):
    """Raised when a worker operation cannot be performed safely."""


def _copy_json(value: object) -> object:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError, RecursionError) as exc:
        raise WorkerError("workflow and input must contain finite JSON values") from exc


class LocalWorkerManager:
    """Own cooperative worker threads and durable node-boundary checkpoints.

    Pause and cancel take effect at node boundaries. Checkpoints are written
    before a node begins and after each successful node. A restart may replay
    the in-flight node once; this is safe because only deterministic offline
    simulation primitives are exposed.
    """

    def __init__(
        self,
        journal: ExecutionJournal | None = None,
        checkpoint_dir: str | Path | None = None,
        *,
        execute_node: Callable | None = None,
    ) -> None:
        self.journal = journal or ExecutionJournal()
        self.checkpoint_dir = Path(checkpoint_dir) if checkpoint_dir else DEFAULT_CHECKPOINT_DIR
        self._execute_node = execute_node
        self._lock = threading.RLock()
        self._workers: dict[str, dict] = {}

    def _ensure_checkpoint_dir(self) -> None:
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        info = self.checkpoint_dir.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise WorkerError("checkpoint path must be a real, non-symlink directory")
        if info.st_mode & 0o077:
            raise WorkerError("checkpoint directory permissions must be 700")

    def _checkpoint_path(self, execution_id: str) -> Path:
        if not isinstance(execution_id, str) or not execution_id.replace("-", "").isalnum() or len(execution_id) != 36:
            raise WorkerError("invalid execution ID")
        return self.checkpoint_dir / (execution_id + ".json")

    def _save_checkpoint(self, execution_id: str, document: dict) -> None:
        self._ensure_checkpoint_dir()
        raw = (json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        if len(raw) > MAX_CHECKPOINT_BYTES:
            raise WorkerError("checkpoint exceeds the 8 MiB size limit")
        descriptor, temporary_name = tempfile.mkstemp(prefix=".checkpoint-", suffix=".tmp", dir=self.checkpoint_dir)
        temporary = Path(temporary_name)
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self._checkpoint_path(execution_id))
            directory_fd = os.open(self.checkpoint_dir, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            temporary.unlink(missing_ok=True)

    def _load_checkpoint(self, execution_id: str) -> dict:
        self._ensure_checkpoint_dir()
        path = self._checkpoint_path(execution_id)
        try:
            info = path.lstat()
        except OSError as exc:
            raise WorkerError("checkpoint is missing or unavailable") from exc
        if not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_mode & 0o077:
            raise WorkerError("checkpoint must be a private regular non-symlink file")
        if info.st_size > MAX_CHECKPOINT_BYTES:
            raise WorkerError("checkpoint exceeds the 8 MiB size limit")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise WorkerError("checkpoint is unreadable or malformed") from exc
        if not isinstance(data, dict) or data.get("schema_version") != 1 or data.get("execution_id") != execution_id:
            raise WorkerError("checkpoint schema or execution identity is invalid")
        if not isinstance(data.get("workflow"), dict) or not isinstance(data.get("queue"), list):
            raise WorkerError("checkpoint workflow or queue is invalid")
        if not isinstance(data.get("outputs"), dict) or not isinstance(data.get("trace"), list):
            raise WorkerError("checkpoint outputs or trace is invalid")
        if not isinstance(data.get("steps"), int) or isinstance(data.get("steps"), bool) or data["steps"] < 0:
            raise WorkerError("checkpoint step count is invalid")
        return data

    def _runtime_helpers(self):
        runtime = _load_v09_runtime()
        execute = self._execute_node or runtime._execute
        return execute, runtime._edges

    def _ensure_capacity(self) -> None:
        with self._lock:
            active = sum(1 for worker in self._workers.values() if worker["thread"].is_alive())
            if active >= MAX_ACTIVE_WORKERS:
                raise WorkerError(f"local worker limit reached ({MAX_ACTIVE_WORKERS}); wait for an active execution to finish")

    def start(self, workflow: object, *, input_data: object = None, max_steps: int = 500) -> dict:
        self._ensure_capacity()
        document = _copy_json(workflow)
        payload = _copy_json(input_data)
        validation = validate_canonical(document)
        if not validation["valid"]:
            raise WorkerError("invalid canonical workflow: " + "; ".join(validation["errors"][:8]))
        if isinstance(max_steps, bool) or not isinstance(max_steps, int) or not 1 <= max_steps <= 5000:
            raise WorkerError("max_steps must be an integer from 1 through 5000")
        sensitive = _sensitive_paths({"workflow": document, "input": payload})
        if sensitive:
            raise WorkerError("worker refused likely secret-bearing fields: " + ", ".join(sensitive))
        record = self.journal.create(document["id"])
        nodes = {node["id"]: node for node in document["nodes"]}
        start_id = document["start"]
        supplied = payload if payload is not None else nodes[start_id].get("params", {}).get("payload", {})
        checkpoint = {
            "schema_version": 1,
            "execution_id": record["id"],
            "workflow": document,
            "input_data": payload,
            "max_steps": max_steps,
            "queue": [[start_id, supplied]],
            "outputs": {},
            "trace": [],
            "scheduled": [],
            "steps": 0,
            "status": "queued",
        }
        self._save_checkpoint(record["id"], checkpoint)
        self._launch(record["id"])
        return self.journal.get(record["id"])

    def _launch(self, execution_id: str) -> None:
        with self._lock:
            current = self._workers.get(execution_id)
            if current and current["thread"].is_alive():
                raise WorkerError("worker is already active")
            active = sum(1 for worker in self._workers.values() if worker["thread"].is_alive())
            if active >= MAX_ACTIVE_WORKERS:
                raise WorkerError(f"local worker limit reached ({MAX_ACTIVE_WORKERS})")
            control = {"pause": threading.Event(), "cancel": threading.Event(), "wake": threading.Event()}
            thread = threading.Thread(
                target=self._run,
                args=(execution_id, control),
                name="mcn-worker-" + execution_id[:8],
                daemon=True,
            )
            self._workers[execution_id] = {**control, "thread": thread}
            thread.start()

    def _wait_boundary(self, execution_id: str, control: dict) -> bool:
        if control["cancel"].is_set():
            return False
        if control["pause"].is_set():
            record = self.journal.get(execution_id)
            if record and record["state"] == "running":
                self.journal.transition(execution_id, "paused", expected_version=record["version"])
            while control["pause"].is_set() and not control["cancel"].is_set():
                control["wake"].wait(0.2)
                control["wake"].clear()
            if control["cancel"].is_set():
                return False
            record = self.journal.get(execution_id)
            if record and record["state"] == "paused":
                self.journal.transition(execution_id, "running", expected_version=record["version"])
        return not control["cancel"].is_set()

    def _run(self, execution_id: str, control: dict) -> None:
        try:
            checkpoint = self._load_checkpoint(execution_id)
            record = self.journal.get(execution_id)
            if record is None:
                raise WorkerError("execution record disappeared")
            if record["state"] == "queued":
                self.journal.transition(execution_id, "running", expected_version=record["version"])
            elif record["state"] == "paused":
                self.journal.transition(execution_id, "running", expected_version=record["version"])
            elif record["state"] != "running":
                raise WorkerError("execution is not in a resumable worker state")

            workflow = checkpoint["workflow"]
            nodes = {node["id"]: node for node in workflow["nodes"]}
            inbound: dict[str, list[str]] = defaultdict(list)
            parents: dict[str, set[str]] = defaultdict(set)
            for source, edges in workflow.get("connections", {}).items():
                for edge in edges:
                    target = edge.get("to") if isinstance(edge, dict) else edge
                    inbound[target].append(source)
                    parents[target].add(source)
            queue = deque((item[0], item[1]) for item in checkpoint["queue"])
            outputs = checkpoint["outputs"]
            trace = checkpoint["trace"]
            scheduled = set(checkpoint["scheduled"])
            steps = checkpoint["steps"]
            execute, edges_for = self._runtime_helpers()

            while queue:
                if not self._wait_boundary(execution_id, control):
                    self._finish_cancelled(execution_id, checkpoint, queue, outputs, trace, scheduled, steps)
                    return
                node_id, supplied = queue[0]
                checkpoint.update({
                    "queue": list(queue), "outputs": outputs, "trace": trace,
                    "scheduled": sorted(scheduled), "steps": steps, "status": "running",
                })
                self._save_checkpoint(execution_id, checkpoint)
                queue.popleft()
                if node_id in outputs:
                    checkpoint["queue"] = list(queue)
                    self._save_checkpoint(execution_id, checkpoint)
                    continue
                if node_id != workflow["start"] and parents[node_id]:
                    if not all(parent in outputs for parent in parents[node_id]):
                        queue.append((node_id, supplied))
                        if all(parent in scheduled for parent in parents[node_id]):
                            trace.append({"node": node_id, "state": "waiting_for_inputs"})
                            checkpoint.update({"queue": list(queue), "trace": trace, "status": "blocked"})
                            self._save_checkpoint(execution_id, checkpoint)
                            self._finish(execution_id, "failed", "WORKFLOW_BLOCKED")
                            return
                        checkpoint["queue"] = list(queue)
                        self._save_checkpoint(execution_id, checkpoint)
                        continue
                    inputs = [outputs[parent] for parent in inbound[node_id]]
                else:
                    inputs = [supplied]
                steps += 1
                if steps > checkpoint["max_steps"]:
                    checkpoint.update({"queue": list(queue), "steps": steps, "status": "step_limit_reached"})
                    self._save_checkpoint(execution_id, checkpoint)
                    self._finish(execution_id, "failed", "STEP_LIMIT_REACHED")
                    return
                node = nodes[node_id]
                attempts = node.get("retry", {}).get("max_attempts", 1)
                error = None
                for attempt in range(1, attempts + 1):
                    if not self._wait_boundary(execution_id, control):
                        queue.appendleft((node_id, supplied))
                        self._finish_cancelled(execution_id, checkpoint, queue, outputs, trace, scheduled, steps)
                        return
                    try:
                        result = execute(node, inputs, "simulation")
                        error = None
                        break
                    except Exception as exc:
                        error = str(exc)
                        delay = min(float(node.get("retry", {}).get("delay_seconds", 0)), 2.0)
                        deadline = time.monotonic() + delay
                        while time.monotonic() < deadline:
                            if control["cancel"].is_set() or control["pause"].is_set():
                                break
                            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
                if error is not None:
                    trace.append({"node": node_id, "state": "failed", "attempts": attempts, "error": error})
                    checkpoint.update({"queue": list(queue), "trace": trace, "steps": steps, "status": "failed"})
                    self._save_checkpoint(execution_id, checkpoint)
                    self._finish(execution_id, "failed", "NODE_EXECUTION_FAILED")
                    return
                outputs[node_id] = result
                scheduled.add(node_id)
                trace.append({"node": node_id, "state": "completed", "attempts": attempt})
                branch = result.get("branch") if isinstance(result, dict) else None
                for target in edges_for(workflow, node_id, branch):
                    queue.append((target, result))
                checkpoint.update({
                    "queue": list(queue), "outputs": outputs, "trace": trace,
                    "scheduled": sorted(scheduled), "steps": steps, "status": "running",
                })
                self._save_checkpoint(execution_id, checkpoint)

            checkpoint.update({"queue": [], "outputs": outputs, "trace": trace, "scheduled": sorted(scheduled), "steps": steps, "status": "completed"})
            self._save_checkpoint(execution_id, checkpoint)
            self._finish(execution_id, "completed")
        except Exception:
            self._finish(execution_id, "failed", "WORKER_INTERNAL_ERROR")
        finally:
            with self._lock:
                self._workers.pop(execution_id, None)

    def _finish(self, execution_id: str, target: str, reason: str | None = None) -> None:
        record = self.journal.get(execution_id)
        if not record or record["state"] in {"completed", "cancelled", "failed"}:
            return
        try:
            if target == "cancelled" and record["state"] == "running":
                record = self.journal.transition(execution_id, "cancel_requested", expected_version=record["version"])
            if target == "cancelled" and record["state"] in {"cancel_requested", "paused"}:
                self.journal.transition(execution_id, "cancelled", expected_version=record["version"])
            elif target == "failed":
                self.journal.transition(execution_id, "failed", expected_version=record["version"], reason_code=reason or "WORKER_FAILED")
            elif target == "completed":
                self.journal.transition(execution_id, "completed", expected_version=record["version"])
        except ExecutionJournalError:
            pass

    def _finish_cancelled(self, execution_id: str, checkpoint: dict, queue, outputs, trace, scheduled, steps) -> None:
        checkpoint.update({"queue": list(queue), "outputs": outputs, "trace": trace, "scheduled": sorted(scheduled), "steps": steps, "status": "cancelled"})
        self._save_checkpoint(execution_id, checkpoint)
        self._finish(execution_id, "cancelled")

    def pause(self, execution_id: str) -> dict:
        with self._lock:
            worker = self._workers.get(execution_id)
            if not worker or not worker["thread"].is_alive():
                raise WorkerError("no active worker exists to pause")
            worker["pause"].set()
            worker["wake"].set()
        return self.journal.get(execution_id)

    def resume(self, execution_id: str) -> dict:
        with self._lock:
            worker = self._workers.get(execution_id)
            if worker and worker["thread"].is_alive():
                worker["pause"].clear()
                worker["wake"].set()
                return self.journal.get(execution_id)
        self._ensure_capacity()
        record = self.journal.get(execution_id)
        if record is None or record["state"] not in {"paused", "interrupted"}:
            raise WorkerError("only paused or interrupted executions can be resumed")
        checkpoint = self._load_checkpoint(execution_id)
        if checkpoint.get("status") in {"completed", "cancelled"}:
            raise WorkerError("terminal checkpoint cannot be resumed")
        if record["state"] == "interrupted":
            self.journal.transition(execution_id, "queued", expected_version=record["version"])
        self._launch(execution_id)
        return self.journal.get(execution_id)

    def cancel(self, execution_id: str) -> dict:
        with self._lock:
            worker = self._workers.get(execution_id)
            if worker and worker["thread"].is_alive():
                worker["cancel"].set()
                worker["pause"].clear()
                worker["wake"].set()
                return self.journal.get(execution_id)
        record = self.journal.get(execution_id)
        if record is None:
            raise WorkerError("execution record was not found")
        if record["state"] in {"queued", "paused", "interrupted"}:
            if record["state"] == "interrupted":
                record = self.journal.transition(execution_id, "queued", expected_version=record["version"])
            return self._finish_cancelled_offline(execution_id, record)
        if record["state"] == "running":
            record = self.journal.transition(execution_id, "cancel_requested", expected_version=record["version"])
            return self.journal.transition(execution_id, "cancelled", expected_version=record["version"])
        raise WorkerError("execution is already terminal")

    def _finish_cancelled_offline(self, execution_id: str, record: dict) -> dict:
        checkpoint = self._load_checkpoint(execution_id)
        checkpoint["status"] = "cancelled"
        self._save_checkpoint(execution_id, checkpoint)
        return self.journal.transition(execution_id, "cancelled", expected_version=record["version"])

    def recover_interrupted(self) -> list[dict]:
        """Mark stale queued/running records interrupted; never resume automatically."""
        recovered = self.journal.recover_interrupted()
        with self._lock:
            active = {key for key, value in self._workers.items() if value["thread"].is_alive()}
        for record in self.journal.list():
            if record["state"] == "queued" and record["id"] not in active:
                started = self.journal.transition(record["id"], "running", expected_version=record["version"])
                interrupted = self.journal.transition(
                    record["id"], "interrupted", expected_version=started["version"],
                    reason_code="PROCESS_RESTARTED",
                )
                recovered.append(interrupted)
        return recovered

    def list_executions(self, limit: int = 50) -> list[dict]:
        records = self.journal.list(limit)
        result = []
        for record in records:
            item = dict(record)
            try:
                checkpoint = self._load_checkpoint(record["id"])
                item["checkpoint"] = {
                    "available": True,
                    "completed_nodes": sum(1 for row in checkpoint["trace"] if row.get("state") == "completed"),
                    "pending_nodes": len(checkpoint["queue"]),
                    "steps": checkpoint["steps"],
                }
            except WorkerError:
                item["checkpoint"] = {"available": False}
            result.append(item)
        return result

    def get_execution(self, execution_id: str) -> dict | None:
        record = self.journal.get(execution_id)
        if record is None:
            return None
        checkpoint = self._load_checkpoint(execution_id)
        return {"execution": record, "checkpoint": checkpoint}

