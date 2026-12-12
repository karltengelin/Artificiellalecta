"""Tillfällig kapitaldialog i den inloggade Certa-sessionen."""

from dataclasses import dataclass, field
from threading import Lock


@dataclass(frozen=True)
class Turn:
    key: str
    question: str
    context: tuple[str, ...]
    answer: str
    path: str
    labels: tuple[str, ...]


@dataclass
class LakebaseChat:
    lock: Lock = field(default_factory=Lock, repr=False)
    _snapshots: dict[str, tuple[tuple[str, str, str], tuple[Turn, ...]]] = field(default_factory=dict, repr=False)

    def history(self, scope: tuple[str, str, str]) -> tuple[Turn, ...]:
        snapshot = self._snapshots.get(scope[2])
        return snapshot[1] if snapshot and snapshot[0] == scope else ()

    def remember(self, scope: tuple[str, str, str], turn: Turn) -> None:
        """Anropas under låset som också skyddar läsning och modellanrop vid inskick."""
        self._snapshots[scope[2]] = scope, (*self.history(scope)[-11:], turn)
