"""Add tenant-scoped knowledge documents and chunks."""
from alembic import op
from app.db import Base
from app import models  # noqa: F401

revision = "0002_knowledge"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    bind = op.get_bind()
    Base.metadata.tables["knowledge_chunks"].drop(bind=bind, checkfirst=True)
    Base.metadata.tables["knowledge_documents"].drop(bind=bind, checkfirst=True)
