"""Create account and tenant-owned screening tables."""
from alembic import op
from app.services.database import Base
from app.services import models  # noqa: F401

revision = "0001_relational_tenant_store"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind())

def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
