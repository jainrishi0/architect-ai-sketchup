"""Serialized, idempotent CAD command dispatch primitives."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Callable, Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class PlannedOperation:
    operation_id: str
    adapter: str
    action: str
    target_path: str | None = None
    dry_run: bool = True


class SerializedCommandQueue(Generic[T]):
    """Run one adapter operation at a time and suppress duplicate operation IDs."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._completed: dict[str, T] = {}

    def dispatch(self, operation: PlannedOperation, execute: Callable[[PlannedOperation], T]) -> T:
        if operation.operation_id in self._completed:
            return self._completed[operation.operation_id]
        with self._lock:
            if operation.operation_id in self._completed:
                return self._completed[operation.operation_id]
            result = execute(operation)
            self._completed[operation.operation_id] = result
            return result

    def completed_ids(self) -> tuple[str, ...]:
        return tuple(self._completed)
