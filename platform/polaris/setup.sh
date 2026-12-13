#!/bin/sh
# Create the OpsPulse catalog and a pipeline principal in Polaris, then
# write Trino's Iceberg catalog file with that principal's credentials.
# Safe to re-run: existing objects and credentials are kept.
set -eu
apk add --no-cache jq >/dev/null

API=http://polaris:8181/api
CATALOG=opspulse
PRINCIPAL=opspulse_pipeline

TOKEN=$(curl -sf -X POST "$API/catalog/v1/oauth/tokens" \
  -d grant_type=client_credentials -d client_id=root \
  -d client_secret=s3cr3t -d scope=PRINCIPAL_ROLE:ALL | jq -r .access_token)

call() {  # call METHOD PATH [JSON] -> prints body; tolerates 409 Conflict
  code=$(curl -s -o /tmp/body -w '%{http_code}' -X "$1" "$API/management/v1$2" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
    ${3:+-d "$3"})
  case "$code" in 2??|409) cat /tmp/body ;;
    *) echo "FAILED $1 $2 -> $code: $(cat /tmp/body)" >&2; exit 1 ;; esac
}

call POST /catalogs '{"catalog": {"name": "'$CATALOG'", "type": "INTERNAL",
  "properties": {"default-base-location": "s3://opspulse-lake",
    "polaris.config.drop-with-purge.enabled": "true"},
  "storageConfigInfo": {"storageType": "S3",
    "allowedLocations": ["s3://opspulse-lake"],
    "endpoint": "http://localhost:19000",
    "endpointInternal": "http://rustfs:9000",
    "pathStyleAccess": true, "region": "us-west-2"}}}' >/dev/null
# Trino's DROP TABLE purges data files, and dbt-trino drops tables on
# every rebuild; Polaris refuses purges unless the catalog allows them.

# Keep existing credentials: a running Trino holds them. Only (re)create
# the principal when no catalog file has been written yet.
if [ -f /out/opspulse.properties ] && [ "$(curl -s -o /dev/null -w '%{http_code}' \
     "$API/management/v1/principals/$PRINCIPAL" -H "Authorization: Bearer $TOKEN")" = 200 ]; then
  cp /out/polaris_pipeline.env /host/
  echo "Polaris catalog '$CATALOG' ready; existing credentials kept."
  exit 0
fi
curl -s -o /dev/null -X DELETE "$API/management/v1/principals/$PRINCIPAL" \
  -H "Authorization: Bearer $TOKEN"
CREDS=$(call POST /principals '{"principal": {"name": "'$PRINCIPAL'"}}')
ID=$(echo "$CREDS" | jq -r .credentials.clientId)
SECRET=$(echo "$CREDS" | jq -r .credentials.clientSecret)

call POST /principal-roles '{"principalRole": {"name": "pipeline"}}' >/dev/null
call POST "/catalogs/$CATALOG/catalog-roles" \
  '{"catalogRole": {"name": "content_manager"}}' >/dev/null
call PUT "/principals/$PRINCIPAL/principal-roles" \
  '{"principalRole": {"name": "pipeline"}}' >/dev/null
call PUT "/principal-roles/pipeline/catalog-roles/$CATALOG" \
  '{"catalogRole": {"name": "content_manager"}}' >/dev/null
call PUT "/catalogs/$CATALOG/catalog-roles/content_manager/grants" \
  '{"type": "catalog", "privilege": "CATALOG_MANAGE_CONTENT"}' >/dev/null

cat > /out/opspulse.properties <<EOF
connector.name=iceberg
iceberg.catalog.type=rest
iceberg.rest-catalog.uri=http://polaris:8181/api/catalog
iceberg.rest-catalog.warehouse=$CATALOG
iceberg.rest-catalog.security=OAUTH2
iceberg.rest-catalog.oauth2.credential=$ID:$SECRET
iceberg.rest-catalog.oauth2.scope=PRINCIPAL_ROLE:ALL
# Phase 0: static storage keys. Polaris credential vending against RustFS
# returned keys RustFS rejected; revisit for the governance chapter.
iceberg.rest-catalog.vended-credentials-enabled=false
fs.native-s3.enabled=true
s3.endpoint=http://rustfs:9000
s3.aws-access-key=opspulse_root
s3.aws-secret-key=opspulse_pass
s3.region=us-west-2
s3.path-style-access=true
EOF
# Host-side clients (PyIceberg, DuckDB) read the same credentials from
# platform/.local/polaris_pipeline.env.
printf 'POLARIS_CLIENT_ID=%s\nPOLARIS_CLIENT_SECRET=%s\n' "$ID" "$SECRET" \
  > /out/polaris_pipeline.env
cp /out/polaris_pipeline.env /host/
echo "Polaris catalog '$CATALOG' ready; Trino catalog file written."
