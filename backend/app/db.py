from pymongo import MongoClient
from pymongo.database import Database
from app.config import settings

# Single shared MongoClient reused across all requests (connection pooling).
_client: MongoClient | None = None


def get_client() -> MongoClient:
    """Return the shared MongoClient, initializing it once on first use."""
    global _client
    if _client is None:
        _client = MongoClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
        )
    return _client


def get_db() -> Database:
    """Return the application MongoDB database using the shared client."""
    return get_client().get_default_database(default=settings.mongo_db_name)


def ping_db() -> str:
    """Ping the database and return its name if reachable."""
    db = get_db()
    db.command("ping")
    return db.name


def close_db() -> None:
    """Close the shared MongoClient on application shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
