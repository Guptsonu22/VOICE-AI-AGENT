from __future__ import annotations

from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository


async def ensure_databases_ready(pg_repo: PostgresRepository, mongo_repo: MongoRepository) -> None:
    """Initialize PostgreSQL schema & MongoDB indexes and seed deterministic mock data if empty."""
    pg_repo.ensure_seeded_if_empty()
    await mongo_repo.ensure_seeded_if_empty()


async def reset_all_demo_data(pg_repo: PostgresRepository, mongo_repo: MongoRepository) -> dict[str, int]:
    """Reset both PostgreSQL and MongoDB to the canonical initial demo state."""
    pg_counts = pg_repo.reset_demo_data()
    mongo_counts = await mongo_repo.reset_demo_data()
    return {**pg_counts, **mongo_counts}
