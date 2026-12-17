"""Merge analytics warehouse and offline model-evaluation migration heads."""

from typing import Sequence, Union


revision: str = "f1e2d3c4b5a6"
down_revision: Union[str, Sequence[str], None] = (
    "g1a2b3c4d5e6",
    "a7b8c9d0e1f2",
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
