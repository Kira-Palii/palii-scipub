"""index on category

Revision ID: 3e1ff17dbc72
Revises: cdbc0b9f0fd0
Create Date: 2027-01-01 23:24:56.474838

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3e1ff17dbc72"
down_revision: str | Sequence[str] | None = "cdbc0b9f0fd0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""

    with op.batch_alter_table("publications", schema=None) as batch_op:
        batch_op.create_index("ix_publications_category", ["category"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""

    with op.batch_alter_table("publications", schema=None) as batch_op:
        batch_op.drop_index("ix_publications_category")
