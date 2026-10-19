"""DeepSight piracy deduplication smoke test; NO database or RabbitMQ calls.

Place this file in C:\\DeepSight-AI, then run:
    python test_piracy_dedup_safe.py

Only handle_piracy_parsed() is extracted from data.py via Python AST; importing
that module would create live connections at import time, so we don't do it.
"""

import ast
import datetime
import hashlib
import logging
from pathlib import Path
import uuid

SOURCE = Path(__file__).resolve().parent / "data_processor" / "src" / "data.py"

if not SOURCE.is_file():
    raise SystemExit(f"Couldn't find {SOURCE}. Put this test in the DeepSight-AI project root.")

source_text = SOURCE.read_text(encoding="utf-8-sig")
tree = ast.parse(source_text, filename=str(SOURCE))

# Guard against automatically recreating/dropping the database at service startup.
unsafe_init = [
    node for node in tree.body
    if isinstance(node, ast.Expr)
    and isinstance(node.value, ast.Call)
    and isinstance(node.value.func, ast.Attribute)
    and node.value.func.attr == "init_database"
]
if unsafe_init:
    print("WARNING: data.py still calls init_database() at module level.")
    print("Do NOT restart the data processor; Tables.sql contains DROP TABLE statements.")
else:
    print("PASS: No module-level init_database() call in data.py.")

handler_nodes = [
    node for node in tree.body
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    and node.name == "handle_piracy_parsed"
]
if len(handler_nodes) != 1:
    raise SystemExit("Expected exactly one handle_piracy_parsed() in data.py.")


class FakeDB:
    def __init__(self):
        self.incidents = {}
        self.hashes = []

    def get_source_id(self, url):
        return 10

    def get_location_id(self, grid):
        return 20

    def get_or_create_piracy_hash_id(self, source_id, location_id, content_hash):
        assert content_hash, "The hash must not be empty"
        self.hashes.append(content_hash)
        return 30

    def insert_piracy_data(self, source_id, location_id, hash_id, incident_id, parsed_data, parsed_at):
        if incident_id in self.incidents:
            return False
        self.incidents[incident_id] = dict(parsed_data)
        return True


class FakePublisher:
    def __init__(self):
        self.sent = []

    def publish(self, routing_key, message):
        self.sent.append((routing_key, message))


db = FakeDB()
publisher = FakePublisher()
ctx = {
    "db_access": db,
    "publisher": publisher,
    "logger": logging.getLogger("piracy-dedup-smoke-test"),
    "uuid": uuid,
    "datetime": datetime.datetime,
    "build_piracy_rag_dataset": lambda incident_id: [{"incident_id": incident_id}],
}

# Only execute this one function definition, never the original module body.
node = handler_nodes[0]
node.decorator_list = []
sandbox = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
exec(compile(sandbox, str(SOURCE), "exec"), ctx)
handle = ctx["handle_piracy_parsed"]


def message(report_text):
    return {
        "grid": "TEST-GRID",
        "url": "https://example.com/piracy-test",
        "timestamp": 1770000000.0,
        "parsed_data": {
            "incident_date": "2026-02-01T00:00:00+00:00",
            "description": report_text,
            "hash_id": hashlib.sha256(report_text.encode("utf-8")).hexdigest(),
        },
    }


handle(message("Test report 1"))
assert len(db.incidents) == 1, f"First report didn't insert exactly once: {len(db.incidents)}"
assert len(publisher.sent) == 1, "New incident wasn't sent to RAG exactly once"
print("PASS: First incident stored and sent to RAG once.")

handle(message("Test report 1"))
assert len(db.incidents) == 1, "Duplicate incident was stored again"
assert len(publisher.sent) == 1, "Duplicate incident was sent to RAG again"
print("PASS: Repeated incident skipped, with no duplicate RAG publication.")

handle(message("Test report 2"))
assert len(db.incidents) == 2, "Different report wasn't stored"
assert len(publisher.sent) == 2, "Different report wasn't sent to RAG"
assert all(db.hashes), "Empty content hash was used"
print("PASS: Different incident gets a different ID and is indexed once.")
print("PASS: No PostgreSQL records or RabbitMQ queues were touched by this test.")
