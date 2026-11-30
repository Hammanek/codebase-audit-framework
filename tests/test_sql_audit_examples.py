import sqlite3
import unittest


class SqlAuditExampleTests(unittest.TestCase):
    def test_explain_query_plan_uses_non_mutating_engine_specific_form(self):
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute("INSERT INTO items(value) VALUES (?)", ("fixture",))
        rows = connection.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM items WHERE id = ?", (1,)
        ).fetchall()
        self.assertTrue(rows)
        self.assertTrue(any("USING" in str(row) for row in rows), rows)

    def test_query_only_is_connection_local_and_blocks_fixture_writes(self):
        connection = sqlite3.connect(":memory:")
        self.addCleanup(connection.close)
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO items(id) VALUES (1)")
        self.assertEqual(connection.execute("PRAGMA query_only;").fetchone(), (0,))
        connection.execute("PRAGMA query_only = ON")
        self.assertEqual(connection.execute("SELECT id FROM items").fetchall(), [(1,)])
        with self.assertRaises(sqlite3.OperationalError):
            connection.execute("INSERT INTO items(id) VALUES (2)")

        independent = sqlite3.connect(":memory:")
        self.addCleanup(independent.close)
        self.assertEqual(independent.execute("PRAGMA query_only;").fetchone(), (0,))
        independent.execute("CREATE TABLE items (id INTEGER PRIMARY KEY)")
        independent.execute("INSERT INTO items(id) VALUES (1)")
        self.assertEqual(independent.execute("PRAGMA query_only;").fetchone(), (0,))


if __name__ == "__main__":
    unittest.main()
