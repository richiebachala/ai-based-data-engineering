# platform/

The OpsPulse platform as one Docker Compose file, `compose.yaml`. Every
chapter runs against it. The model server, Ollama, runs natively on the host
so it can use the GPU; containers reach it at `host.docker.internal`.

Local development only: the passwords in `compose.yaml` are fixed demo
values, and Trino here has no authentication. Chapter 13 shows how to add it.

## Start it

The core services run with no profile:

```bash
docker compose -f platform/compose.yaml up -d --wait
```

Add a profile when a chapter needs it:

```bash
docker compose -f platform/compose.yaml --profile pipelines up -d --wait
docker compose -f platform/compose.yaml --profile ops up -d --wait
```

## Services

| Service | Profile | Host port | What it is |
|---|---|---|---|
| `rustfs` | core | 19000, 19001 | S3-compatible object storage for the Iceberg files |
| `postgres` | core | 5432 | Polaris metastore, plus the platform database (pgvector) |
| `polaris` | core | 8181, 8182 | Apache Polaris, the Iceberg REST catalog |
| `trino` | core | 8080 | The query engine the agents and dbt use |
| `lineage-receiver` | core | 15000 | Stores OpenLineage events from `dbt-ol` and Airflow |
| `airflow` | `pipelines` | 8088 | Airflow 3 with OpenLineage (Chapter 11) |
| `otel-collector` | `ops` | 4317, 4318 | OpenTelemetry Collector for agent traces (Chapter 12) |
| `otlp-receiver` | `ops` | none | Writes the collector's spans to Postgres |
| `litellm` | `ops` | 4000 | Model gateway for routing (Chapter 12) |

`bucket-setup`, `polaris-bootstrap`, `polaris-setup` and `airflow-db-setup`
are one-shot jobs that run before the services that need them.

## Folders

| Folder | What |
|---|---|
| `postgres/` | `init.sql`: databases and extensions created on first start |
| `polaris/` | `setup.sh`: the `opspulse` catalog, a pipeline principal, and Trino's catalog file |
| `trino/` | JVM and file-cache settings for a laptop |
| `receivers/` | The lineage and OTLP receivers (one image) |
| `airflow/` | The Airflow image and the Chapter 11 DAGs |
| `otel/` | The collector config and a test span |

Chapter 14 walks through the three profiles as Listing 14-1.
