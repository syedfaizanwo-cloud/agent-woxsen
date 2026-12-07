import os
from sqlalchemy import Column, MetaData, String, Table, create_engine

DATABASE_URL = os.environ.get("AGENTLOCK_DATABASE_URL", "sqlite:///agentlock.db")
engine = create_engine(DATABASE_URL)
metadata = MetaData()
agents = Table("agents", metadata,
               Column("id", String(24), primary_key=True),
               Column("name", String(80), nullable=False))
