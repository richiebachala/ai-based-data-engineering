"""OTLP/HTTP trace receiver: one row per span in traces.spans.

Accepts protobuf (the default for every OTel SDK and the Collector's
otlphttp exporter) and JSON on POST /v1/traces. Postgres has no
OpenTelemetry exporter, so this is the whole "exporter".
"""
import gzip
import json
import os
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg
from google.protobuf.json_format import MessageToDict
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

DSN = os.environ.get(
    "DATABASE_URL", "postgresql://opspulse:opspulse@postgres/opspulse"
)

DDL = """
CREATE SCHEMA IF NOT EXISTS traces;
CREATE TABLE IF NOT EXISTS traces.spans (
    trace_id       text NOT NULL,
    span_id        text NOT NULL,
    parent_span_id text,
    name           text,
    kind           text,
    start_time     timestamptz,
    end_time       timestamptz,
    status_code    text,
    service_name   text,
    attributes     jsonb NOT NULL DEFAULT '{}',
    PRIMARY KEY (trace_id, span_id)
);
CREATE INDEX IF NOT EXISTS spans_attrs_idx
    ON traces.spans USING gin (attributes);
CREATE INDEX IF NOT EXISTS spans_start_idx ON traces.spans (start_time);
"""

INSERT = """
INSERT INTO traces.spans (trace_id, span_id, parent_span_id, name, kind,
    start_time, end_time, status_code, service_name, attributes)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (trace_id, span_id) DO NOTHING
"""


def value(v):
    """Unwrap an OTLP AnyValue (JSON form) into a plain Python value."""
    (kind, val), = v.items()
    if kind == "intValue":
        return int(val)
    if kind == "arrayValue":
        return [value(x) for x in val.get("values", [])]
    if kind == "kvlistValue":
        return attrs(val.get("values", []))
    return val


def attrs(kvs):
    return {kv["key"]: value(kv["value"]) for kv in kvs or []}


KINDS = ["UNSPECIFIED", "INTERNAL", "SERVER", "CLIENT", "PRODUCER",
         "CONSUMER"]
CODES = ["UNSET", "OK", "ERROR"]


def enum(v, names, prefix):
    """OTLP JSON uses ints, protobuf-to-dict uses names; store names."""
    if v is None:
        return None
    return prefix + names[v] if isinstance(v, int) else v


def ts(nanos):
    return datetime.fromtimestamp(int(nanos) / 1e9, tz=timezone.utc)


def rows(req):
    for rs in req.get("resourceSpans", []):
        service = attrs(rs.get("resource", {}).get("attributes")).get(
            "service.name"
        )
        for scope in rs.get("scopeSpans", []):
            for s in scope.get("spans", []):
                yield (
                    s["traceId"], s["spanId"], s.get("parentSpanId") or None,
                    s.get("name"),
                    enum(s.get("kind"), KINDS, "SPAN_KIND_"), ts(s["startTimeUnixNano"]),
                    ts(s["endTimeUnixNano"]),
                    enum((s.get("status") or {}).get("code"), CODES,
                         "STATUS_CODE_"), service,
                    json.dumps(attrs(s.get("attributes"))),
                )


def connect():
    for attempt in range(30):
        try:
            conn = psycopg.connect(DSN, autocommit=True)
            conn.execute(DDL)
            return conn
        except psycopg.OperationalError:
            time.sleep(2)
    raise SystemExit("postgres not reachable")


CONN = connect()


def to_json(body, content_type):
    """Return the request as OTLP JSON, converting protobuf if needed."""
    if "json" in content_type:
        return json.loads(body)
    msg = ExportTraceServiceRequest()
    msg.ParseFromString(body)
    # protobuf bytes -> hex ids, as the OTLP JSON mapping specifies
    d = MessageToDict(msg)
    for rs in d.get("resourceSpans", []):
        for sc in rs.get("scopeSpans", []):
            for s in sc.get("spans", []):
                for k in ("traceId", "spanId", "parentSpanId"):
                    if k in s:
                        s[k] = _hex(s[k])
    return d


def _hex(b64):
    import base64
    return base64.b64decode(b64).hex()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            if self.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)  # Collector default
            req = to_json(body, self.headers.get("Content-Type", ""))
            with CONN.cursor() as cur:
                cur.executemany(INSERT, list(rows(req)))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"{}")
        except Exception as exc:
            print("rejected export:", repr(exc), flush=True)
            self.send_response(400)
            self.end_headers()

    def do_GET(self):  # health check
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 4318), Handler).serve_forever()
