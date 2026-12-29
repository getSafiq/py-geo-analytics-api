"""FastAPI REST API for spatial queries, GeoJSON XYZ tiles, KNN, and polygon aggregation."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from geoapi.config import Settings
from geoapi.geometry import tile_to_bbox
from geoapi.logging_config import configure_logging
from geoapi.models import (
    FeatureCollection,
    GeoJSONFeature,
    NearestPlaceHit,
    PlaceCreate,
    PolygonAggregationRequest,
    PolygonAggregationResult,
    ZoneAggregationItem,
    ZoneCreate,
)
from geoapi.store import GeoStore, InMemoryGeoStore, PostGISStore


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    parts = [p.strip() for p in bbox.split(",")]
    if len(parts) != 4:
        raise ValueError("bbox must be 'min_lon,min_lat,max_lon,max_lat'")
    min_lon, min_lat, max_lon, max_lat = (float(p) for p in parts)
    if min_lon > max_lon or min_lat > max_lat:
        raise ValueError("bbox min coordinates must be <= max coordinates")
    return (min_lon, min_lat, max_lon, max_lat)


def create_app(store: GeoStore | None = None, settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings()
    configure_logging(cfg.log_level)
    geo_store: GeoStore = store or (
        PostGISStore(cfg.database_url) if cfg.database_url else InMemoryGeoStore()
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):  # type: ignore[no-untyped-def]
        await geo_store.initialize()
        yield

    app = FastAPI(
        title="py-geo-analytics-api",
        version="0.1.0",
        description="Geospatial analytics REST API with PostGIS, GeoJSON tiles, KNN & aggregation.",
        lifespan=lifespan,
    )

    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        if not await geo_store.ping():
            raise HTTPException(status_code=503, detail="Spatial store unavailable")
        return {"status": "ok", "backend": type(geo_store).__name__}

    @app.post("/api/v1/places", response_model=GeoJSONFeature, status_code=201, tags=["places"])
    async def create_place(payload: PlaceCreate) -> GeoJSONFeature:
        return await geo_store.add_place(payload)

    @app.get("/api/v1/places", response_model=FeatureCollection, tags=["places"])
    async def list_places(
        bbox: str | None = Query(default=None, description="min_lon,min_lat,max_lon,max_lat"),
        category: str | None = Query(default=None),
        limit: int = Query(default=500, ge=1, le=5000),
    ) -> FeatureCollection:
        parsed_bbox = None
        if bbox:
            try:
                parsed_bbox = _parse_bbox(bbox)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        return await geo_store.query_places(bbox=parsed_bbox, category=category, limit=limit)

    @app.get("/api/v1/places/nearest", response_model=list[NearestPlaceHit], tags=["spatial"])
    async def nearest_places(
        lon: float = Query(ge=-180.0, le=180.0),
        lat: float = Query(ge=-90.0, le=90.0),
        limit: int = Query(default=5, ge=1, le=100),
        max_distance_meters: float | None = Query(default=None, gt=0.0),
        category: str | None = Query(default=None),
    ) -> list[NearestPlaceHit]:
        return await geo_store.nearest_places(
            lon=lon,
            lat=lat,
            limit=limit,
            max_distance_meters=max_distance_meters,
            category=category,
        )

    @app.get("/api/v1/places/within-radius", response_model=FeatureCollection, tags=["spatial"])
    async def within_radius(
        lon: float = Query(ge=-180.0, le=180.0),
        lat: float = Query(ge=-90.0, le=90.0),
        radius_meters: float = Query(gt=0.0, le=500_000.0),
        category: str | None = Query(default=None),
    ) -> FeatureCollection:
        return await geo_store.within_radius(
            lon=lon, lat=lat, radius_meters=radius_meters, category=category
        )

    @app.get("/api/v1/tiles/{z}/{x}/{y}.geojson", tags=["tiles"])
    async def geojson_tile(
        z: int,
        x: int,
        y: int,
        category: str | None = Query(default=None),
    ) -> JSONResponse:
        try:
            bbox = tile_to_bbox(z, x, y)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        fc = await geo_store.query_places(bbox=bbox, category=category, limit=2000)
        return JSONResponse(
            content=fc.model_dump(),
            media_type="application/geo+json",
            headers={"Cache-Control": "public, max-age=60"},
        )

    @app.post("/api/v1/zones", response_model=GeoJSONFeature, status_code=201, tags=["zones"])
    async def create_zone(payload: ZoneCreate) -> GeoJSONFeature:
        return await geo_store.add_zone(payload)

    @app.get(
        "/api/v1/zones/aggregate", response_model=list[ZoneAggregationItem], tags=["analytics"]
    )
    async def aggregate_zones() -> list[ZoneAggregationItem]:
        return await geo_store.aggregate_by_zones()

    @app.post(
        "/api/v1/analytics/polygon-aggregate",
        response_model=PolygonAggregationResult,
        tags=["analytics"],
    )
    async def polygon_aggregate(payload: PolygonAggregationRequest) -> PolygonAggregationResult:
        return await geo_store.aggregate_polygon(payload.coordinates, category=payload.category)

    return app


app = create_app()
