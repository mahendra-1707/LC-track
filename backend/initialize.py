"""Initialize the schema for the Render database before starting the API."""
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.database.connection import engine

with engine.connect() as connection:
    connection.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
    connection.commit()

command.upgrade(Config("alembic.ini"), "head")
