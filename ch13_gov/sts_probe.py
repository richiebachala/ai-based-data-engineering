"""ch13_gov/sts_probe.py: does Polaris vend keys RustFS accepts?

Throwaway bucket and catalogs only; opspulse and opspulse-lake are not
touched. Run from code/ with the platform up. Prints outcomes, never
the keys, and removes everything it created.
"""
import textwrap
import time

import httpx
from pyarrow import fs

API = "http://localhost:8181/api"
S3 = "localhost:19000"
BUCKET = "sts-probe"
ROOT = {"access_key": "opspulse_root", "secret_key": "opspulse_pass"}
TABLE = {"name": "t", "schema": {"type": "struct", "schema-id": 0,
         "fields": [{"id": 1, "name": "x", "required": False,
                     "type": "int"}]}}
VEND = {"X-Iceberg-Access-Delegation": "vended-credentials"}


def s3(**keys) -> fs.S3FileSystem:
    return fs.S3FileSystem(endpoint_override=S3, scheme="http",
                           region="us-west-2", allow_bucket_creation=True,
                           allow_bucket_deletion=True, **keys)


def storage(name: str, extra: dict) -> dict:
    return {"name": name, "type": "INTERNAL", "properties": {
        "default-base-location": f"s3://{BUCKET}/{name}"},
        "storageConfigInfo": {
            "storageType": "S3", "region": "us-west-2",
            "allowedLocations": [f"s3://{BUCKET}/{name}"],
            "endpoint": f"http://{S3}",
            "endpointInternal": "http://rustfs:9000",
            "pathStyleAccess": True, **extra}}


def tries(label: str, fn) -> None:
    try:
        fn()
        print(f"  {label}: allowed")
    except OSError as e:
        print(f"  {label}: {'denied' if 'ACCESS_DENIED' in str(e) else e}")


token = httpx.post(f"{API}/catalog/v1/oauth/tokens", data={
    "grant_type": "client_credentials", "client_id": "root",
    "client_secret": "s3cr3t", "scope": "PRINCIPAL_ROLE:ALL"}
    ).json()["access_token"]
http = httpx.Client(base_url=API,
                    headers={"Authorization": f"Bearer {token}"})
CATALOGS = {
    "sts_probe_a": {"stsEndpoint": "http://rustfs:9000",
                    "roleArn": "arn:aws:iam::123456789012:role/probe"},
    "sts_probe_b": {"stsUnavailable": True},
}
root = s3(**ROOT)
root.create_dir(BUCKET)
try:
    for name, extra in CATALOGS.items():
        http.post("/management/v1/catalogs",
                  json={"catalog": storage(name, extra)}
                  ).raise_for_status()
        http.put(f"/management/v1/catalogs/{name}/catalog-roles/"
                 "catalog_admin/grants", json={"grant": {
                     "type": "catalog",
                     "privilege": "CATALOG_MANAGE_CONTENT"}}
                 ).raise_for_status()
        http.post(f"/catalog/v1/{name}/namespaces",
                  json={"namespace": ["probe"]}).raise_for_status()
        r = http.post(f"/catalog/v1/{name}/namespaces/probe/tables",
                      json=TABLE, headers=VEND)
        print(f"{name} {sorted(extra)}: HTTP {r.status_code}")
        if r.status_code != 200:
            print(textwrap.fill(r.json()["error"]["message"], 74,
                                initial_indent="  ",
                                subsequent_indent="  "))
            continue
        cfg = {}
        for c in r.json().get("storage-credentials") or []:
            cfg.update(c["config"])
        ms = int(cfg["s3.session-token-expires-at-ms"])
        print("  root key vended:",
              cfg["s3.access-key-id"] == ROOT["access_key"])
        print("  session token:", bool(cfg["s3.session-token"]))
        print("  expires within the hour:",
              0 < ms / 1000 - time.time() <= 3600)
        vended = s3(access_key=cfg["s3.access-key-id"],
                    secret_key=cfg["s3.secret-access-key"],
                    session_token=cfg["s3.session-token"])
        inside = f"{BUCKET}/{name}/probe/t/data/probe.txt"

        def write(path):
            with vended.open_output_stream(path) as out:
                out.write(b"probe")
        tries("write in the table", lambda: write(inside))
        tries("read in the table",
              lambda: vended.open_input_stream(inside).read())
        tries("write elsewhere in the bucket",
              lambda: write(f"{BUCKET}/outside.txt"))
        tries("list opspulse-lake",
              lambda: vended.get_file_info(
                  fs.FileSelector("opspulse-lake")))
finally:
    for name in CATALOGS:
        http.delete(f"/catalog/v1/{name}/namespaces/probe/tables/t")
        http.delete(f"/catalog/v1/{name}/namespaces/probe")
        http.delete(f"/management/v1/catalogs/{name}")
    root.delete_dir(BUCKET)
