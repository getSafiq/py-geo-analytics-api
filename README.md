# py-geo-analytics-api

[![CI](https://github.com/getSafiq/py-geo-analytics-api/actions/workflows/ci.yml/badge.svg)](https://github.com/getSafiq/py-geo-analytics-api/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-3776AB.svg)](https://www.python.org/downloads/)

A **geospatial analytics REST API** built with **FastAPI** and **PostgreSQL + PostGIS** supporting GIST-indexed bounding-box queries, **Web Mercator XYZ GeoJSON tiles**, **K-Nearest-Neighbour (KNN)** geodesic search, radius filtering, and **point-in-polygon spatial aggregations**—with an automatic pure-Python fallback store for instant local testing.

---

## Why / Benefits

- **Real PostGIS spatial SQL**: Uses `GEOMETRY(Point, 4326)` and `GEOMETRY(Polygon, 4326)` with `GIST` indexes, `ST_DWithin` / `ST_Distance` on `geography` for accurate meter-level geodesic distances, KNN `<->` ordering, `ST_MakeEnvelope` tile clipping, and `ST_Within` polygon joins.
- **Map-ready GeoJSON & XYZ tiles**: Every spatial query returns standard RFC 7946 GeoJSON `FeatureCollection` payloads, and `/api/v1/tiles/{z}/{x}/{y}.geojson` serves cacheable `application/geo+json` tiles directly to Leaflet, Mapbox GL, or MapLibre.
- **Zero-friction local development**: Run locally without Docker using the built-in `InMemoryGeoStore` (Haversine + ray-casting point-in-polygon with hole support), then set `GEOAPI_DATABASE_URL` to switch seamlessly to PostGIS.

## Real-World Use Cases

- **Municipal & smart-city Web GIS dashboards**: Aggregate utility assets, clinics, sensors, or citizen reports by administrative ward polygons.
- **Logistics, delivery & field-service routing**: Find the nearest warehouses, technicians, or pickup hubs within a service radius.
- **Environmental & IoT telemetry**: Serve live sensor layers as XYZ GeoJSON tiles and run ad-hoc polygon rollups over user-drawn map selections.

## Who It's For

- GIS developers, backend engineers, and data teams building location-aware APIs on Python and PostGIS.
- Teams wanting a clean, CI-tested PostGIS FastAPI template (tested against `postgis/postgis:16-3.4` on every push).

---

## Features

- **Bounding-box & category spatial queries** (`GET /api/v1/places?bbox=...`)
- **Geodesic K-Nearest-Neighbour search** (`GET /api/v1/places/nearest`) with optional `max_distance_meters`
- **Radius search** (`GET /api/v1/places/within-radius`)
- **XYZ GeoJSON tiles** (`GET /api/v1/tiles/{z}/{x}/{y}.geojson`) with `application/geo+json` & `Cache-Control`
- **Stored zone spatial joins** (`POST /api/v1/zones`, `GET /api/v1/zones/aggregate`)
- **Ad-hoc polygon aggregation** (`POST /api/v1/analytics/polygon-aggregate`) returning count, sum, avg, min, max, and per-category counts

## Architecture

```mermaid
flowchart LR
    Map["Leaflet / MapLibre / Client"] --> API["FastAPI REST API"]
    API -->|XYZ Tiles| Tile["tile_to_bbox(z,x,y)\nST_MakeEnvelope"]
    API -->|KNN & Radius| Spatial["ST_DWithin / ST_Distance / <->"]
    API -->|Polygon Rollups| Agg["ST_Within Spatial Join"]
    Tile --> Store[("PostGIS 16-3.4 (GIST)\nor InMemoryGeoStore")]
    Spatial --> Store
    Agg --> Store
```

## Quick Start

### Local Development (No Database Required)

```bash
git clone https://github.com/getSafiq/py-geo-analytics-api.git
cd py-geo-analytics-api
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

uvicorn geoapi.api:app --reload --port 8000
```

### Docker Compose (FastAPI + PostGIS 16-3.4)

```bash
docker compose up --build
```

## API Reference

| Method | Endpoint | Description |
| ------ | -------- | ----------- |
| `GET` | `/health` | Health check & active spatial backend |
| `POST` | `/api/v1/places` | Create a point feature with numeric `value` and JSONB `properties` |
| `GET` | `/api/v1/places` | Query places by optional `bbox` and `category` (GeoJSON) |
| `GET` | `/api/v1/places/nearest` | K-Nearest-Neighbour search with geodesic `distance_meters` |
| `GET` | `/api/v1/places/within-radius` | Find all places within `radius_meters` of a point |
| `GET` | `/api/v1/tiles/{z}/{x}/{y}.geojson` | XYZ slippy-map GeoJSON tile |
| `POST` | `/api/v1/zones` | Store a named GeoJSON Polygon zone |
| `GET` | `/api/v1/zones/aggregate` | Spatial join aggregating places inside each zone |
| `POST` | `/api/v1/analytics/polygon-aggregate` | Ad-hoc polygon statistics & category breakdown |

## Configuration

| Variable | Default | Description |
| -------- | ------- | ----------- |
| `GEOAPI_DATABASE_URL` | *(unset -> InMemory)* | PostgreSQL + PostGIS DSN |
| `GEOAPI_LOG_LEVEL` | `INFO` | Structured JSON logging level |

## Testing

```bash
# Fast local suite
pytest -v

# Full suite including PostGIS 16-3.4 spatial SQL integration tests
TEST_DATABASE_URL=postgresql://geo:geopassword@localhost:5432/geodb pytest -v
```

## Project Structure

```text
py-geo-analytics-api/
├── src/geoapi/
│   ├── api.py            # FastAPI endpoints & GeoJSON tile responses
│   ├── config.py         # Pydantic Settings
│   ├── geometry.py       # Haversine, XYZ tile bbox, ray-casting PIP
│   ├── logging_config.py # Structured JSON logging
│   ├── models.py         # GeoJSON & analytics Pydantic models
│   └── store.py          # InMemoryGeoStore & PostGISStore
├── tests/
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

## Roadmap

- Mapbox Vector Tile (`.mvt` / `ST_AsMVT`) binary endpoint
- GeoJSON bulk import endpoint for FeatureCollections
- Spatial clustering (DBSCAN / H3 hexagonal binning)

---

## Contributing

Contributions are warmly welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) and explore [`good first issue`](https://github.com/getSafiq/py-geo-analytics-api/labels/good%20first%20issue).

## License

MIT License — see [LICENSE](LICENSE).

## Author

**MD. Safiqul Islam Sumon** — Senior Software Developer (Dhaka, Bangladesh)
- GitHub: [github.com/getSafiq](https://github.com/getSafiq)
- LinkedIn: [linkedin.com/in/safiqul-islam-sumon](https://www.linkedin.com/in/safiqul-islam-sumon/)
