"""Restore the missing parent revision for the analytics schema migration."""

from typing import Sequence, Union


revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, Sequence[str], None] = "e7f8a9b0c1d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
