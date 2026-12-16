"""PostgreSQL implementation of the small DB-API subset used by the pilot."""

import os, re, sqlite3, hashlib


class Record(dict):
    def __getitem__(self, k):
        return list(self.values())[k] if isinstance(k, int) else super().__getitem__(k)


def factory(cur):
    cols = [c.name for c in cur.description or []]
    return lambda row: Record(zip(cols, row))


class Postgres:
    def __init__(self, org):
        import psycopg

        self.conn = psycopg.connect(
            os.environ["DATABASE_URL"],
            connect_timeout=8,
            row_factory=factory,
            prepare_threshold=None,
        )
        self.schema = "cv_" + hashlib.sha256(org.encode()).hexdigest()[:32]
        self.begin()

    def begin(self):
        self.conn.execute("SET LOCAL lock_timeout='10s'")
        self.conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self.schema,))
        self.conn.execute("SET LOCAL search_path TO " + self.schema)

    def executescript(self, script):
        if self.conn.execute("SELECT to_regclass('schema_versions')").fetchone()[0]:
            if self.conn.execute(
                "SELECT 1 FROM schema_versions WHERE version=3"
            ).fetchone():
                return
        if not self.conn.execute(
            "SELECT to_regnamespace(%s)", (self.schema,)
        ).fetchone()[0]:
            self.conn.execute("CREATE SCHEMA IF NOT EXISTS " + self.schema)
        for statement in script.split(";"):
            q = statement.strip()
            if not q or q.startswith("PRAGMA"):
                continue
            q = q.replace("(id INTEGER PRIMARY KEY", "(id SERIAL PRIMARY KEY").replace(
                " COLLATE NOCASE", ""
            )
            self.conn.execute(q)
        for table, col in [("companies", "name"), ("students", "alias")]:
            self.conn.execute(
                f"CREATE UNIQUE INDEX IF NOT EXISTS {table}_lower ON {table}(lower({col}))"
            )

    def execute(self, q, params=()):
        import psycopg

        if q == "BEGIN IMMEDIATE":
            return
        q = (
            q.replace("VALUES(NULL,", "VALUES(DEFAULT,")
            .replace("json_extract(data,'$.kind')", "(data::jsonb->>'kind')")
            .replace(
                "json_set(data,'$.owner',?)",
                "(data::jsonb || jsonb_build_object('owner',?::text))::text",
            )
        )
        q = q.replace(
            "INSERT OR IGNORE INTO suppression VALUES(?,?)",
            "INSERT INTO suppression VALUES(?,?) ON CONFLICT DO NOTHING",
        )
        q = q.replace(
            "WHERE status IN ('Failed','Complete')",
            "WHERE jobs.status IN ('Failed','Complete')",
        )
        try:
            return self.conn.execute(q.replace("%", "%%").replace("?", "%s"), params)
        except psycopg.IntegrityError:
            raise sqlite3.IntegrityError("constraint") from None

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()
