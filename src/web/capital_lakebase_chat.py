"""Tillfällig kapitaldialog i den inloggade Certa-sessionen."""

from dataclasses import dataclass, field
from threading import Lock


@dataclass(frozen=True)
class Turn:
    key: str
    question: str
    context: tuple[str, ...]
    answer: str


@dataclass
class LakebaseChat:
    lock: Lock = field(default_factory=Lock, repr=False)
    _snapshot: tuple[tuple[str, str], tuple[Turn, ...]] | None = field(default=None, repr=False)

    def history(self, scope: tuple[str, str]) -> tuple[Turn, ...]:
        snapshot = self._snapshot
        return snapshot[1] if snapshot and snapshot[0] == scope else ()

    def remember(self, scope: tuple[str, str], turn: Turn) -> None:
        """Anropas under låset som också skyddar läsning och modellanrop vid inskick."""
        self._snapshot = scope, (*self.history(scope)[-11:], turn)
