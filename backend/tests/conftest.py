"""Fixtures pytest : DB factice (aucun réseau, aucune base réelle requise)."""
from __future__ import annotations

from typing import Any

import pytest

from app.schemas import ScanAnalysis, TransferInput


class FakeQuery:
    def __init__(self, items: list[Any]):
        self._items = list(items)

    def filter_by(self, **kwargs: Any) -> "FakeQuery":
        out = self._items
        for key, value in kwargs.items():
            out = [o for o in out if getattr(o, key, None) == value]
        return FakeQuery(out)

    def filter(self, *args: Any, **kwargs: Any) -> "FakeQuery":
        return self

    def order_by(self, *args: Any, **kwargs: Any) -> "FakeQuery":
        return self

    def limit(self, n: int) -> "FakeQuery":
        return FakeQuery(self._items[:n])

    def delete(self) -> int:
        n = len(self._items)
        self._items.clear()
        return n

    def all(self) -> list[Any]:
        return list(self._items)

    def first(self) -> Any | None:
        return self._items[0] if self._items else None

    def count(self) -> int:
        return len(self._items)


class FakeDB:
    """Mini-session SQLAlchemy suffisante pour les routes API en tests."""

    def __init__(self) -> None:
        self.objects: list[Any] = []

    def add(self, obj: Any) -> None:
        self.objects.append(obj)

    def commit(self) -> None:
        pass

    def refresh(self, obj: Any) -> None:
        if getattr(obj, "id", None) is None:
            obj.id = 1000 + len(self.objects)
        if getattr(obj, "created_at", None) is None and "created_at" in getattr(type(obj), "__dict__", {}):
            from datetime import datetime, timezone

            obj.created_at = datetime.now(timezone.utc)

    def delete(self, obj: Any) -> None:
        if obj in self.objects:
            self.objects.remove(obj)

    def query(self, *entities: Any) -> FakeQuery:
        model = entities[0]
        return FakeQuery([o for o in self.objects if isinstance(o, model)])

    def close(self) -> None:
        pass


@pytest.fixture
def fake_db() -> FakeDB:
    return FakeDB()


@pytest.fixture
def transfer_complet() -> TransferInput:
    return TransferInput(
        motif="import_biens",
        sens="sortie",
        montant=38_000.0,
        devise="EUR",
        contrevaleur_fcfa=24_926_366.0,
        pays_contrepartie="France",
        zone_uemoa=False,
        type_reglement="transfert_bancaire",
        date_operation="2025-08-12",
        observations="Acompte de 40 %",
    )


@pytest.fixture
def facture_scan() -> ScanAnalysis:
    return ScanAnalysis(
        nom_fichier="facture.pdf",
        type_document="facture",
        date_document="2025-07-30",
        montant=38_000.0,
        devise="EUR",
        montant_lignes=[20_000.0, 18_000.0],
        mentions_obligatoires_detectees=["numero", "date", "montant", "devise", "vendeur", "acheteur"],
        score_lisibilite=0.85,
        mode_extraction="vision",
    )
