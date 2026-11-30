"""Real MongoDB for integration tests. Every test gets its own database and removes it, even when it fails."""
import os
import unittest
from uuid import uuid4

from pymongo import MongoClient
from pymongo.errors import PyMongoError

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
TEST_DATABASE_PREFIX = "iqana_test_"


def leftover_databases(client: MongoClient) -> list[str]:
    return [name for name in client.list_database_names() if name.startswith(TEST_DATABASE_PREFIX)]


class MongoTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000)
        try:
            cls.client.admin.command("ping")
        except PyMongoError as exc:
            raise AssertionError(
                f"MongoDB is not reachable at {MONGO_URI}. Start it with `make mongo-up`.") from exc

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def setUp(self):
        self.database = f"{TEST_DATABASE_PREFIX}{uuid4().hex[:12]}"
        # Registered before anything is created, so it runs whatever the test does.
        self.addCleanup(self.client.drop_database, self.database)

    def track(self, repository):
        """Close the repository's MongoClient when the test ends."""
        self.addCleanup(repository.client.close)
        return repository

    def raw(self, collection: str):
        return self.client[self.database][collection]
