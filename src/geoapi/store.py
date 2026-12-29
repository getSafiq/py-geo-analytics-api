"""Spatial storage backends: InMemoryGeoStore and PostGISStore."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from geoapi.geometry import haversine_meters, point_in_polygon
from geoapi.models import (
    FeatureCollection,
    GeoJSONFeature,
    NearestPlaceHit,
    PlaceCreate,
    PointGeometry,
    PolygonAggregationResult,
    PolygonGeometry,
    ZoneAggregationItem,
    ZoneCreate,
)


@dataclass(slots=True)
class _PlaceRow:
    id: str
    name: str
    category: str
    lon: float
    lat: float
    value: float
    properties: dict[str, Any]


@dataclass(slots=True)
class _ZoneRow:
    id: str
    name: str
    coordinates: list[list[list[float]]]
    properties: dict[str, Any]


class GeoStore(Protocol):
    async def initialize(self) -> None: ...
    async def ping(self) -> bool: ...
    async def add_place(self, place: PlaceCreate) -> GeoJSONFeature: ...
    async def query_places(
        self,
        *,
        bbox: tuple[float, float, float, float] | None = None,
        category: str | None = None,
        limit: int = 500,
    ) -> FeatureCollection: ...
    async def nearest_places(
        self,
        *,
        lon: float,
        lat: float,
        limit: int = 5,
        max_distance_meters: float | None = None,
        category: str | None = None,
    ) -> list[NearestPlaceHit]: ...
    async def within_radius(
        self,
        *,
        lon: float,
        lat: float,
        radius_meters: float,
        category: str | None = None,
    ) -> FeatureCollection: ...
    async def add_zone(self, zone: ZoneCreate) -> GeoJSONFeature: ...
    async def aggregate_polygon(
        self,
        coordinates: list[list[list[float]]],
        *,
        category: str | None = None,
    ) -> PolygonAggregationResult: ...
    async def aggregate_by_zones(self) -> list[ZoneAggregationItem]: ...


def _to_place_feature(row: _PlaceRow) -> GeoJSONFeature:
    return GeoJSONFeature(
        id=row.id,
        geometry=PointGeometry(coordinates=[row.lon, row.lat]),
        properties={
            "name": row.name,
            "category": row.category,
            "value": row.value,
            **row.properties,
        },
    )


def _to_zone_feature(row: _ZoneRow) -> GeoJSONFeature:
    return GeoJSONFeature(
        id=row.id,
        geometry=PolygonGeometry(coordinates=row.coordinates),
        properties={"name": row.name, **row.properties},
    )


class InMemoryGeoStore:
    """Pure-Python spatial store for fast local development and unit tests."""

    def __init__(self) -> None:
        self._places: list[_PlaceRow] = []
        self._zones: list[_ZoneRow] = []

    async def initialize(self) -> None:
        return None

    async def ping(self) -> bool:
        return True

    async def add_place(self, place: PlaceCreate) -> GeoJSONFeature:
        row = _PlaceRow(
            id=uuid4().hex,
            name=place.name,
            category=place.category,
            lon=place.lon,
            lat=place.lat,
            value=place.value,
            properties=dict(place.properties),
        )
        self._places.append(row)
        return _to_place_feature(row)

    async def query_places(
        self,
        *,
        bbox: tuple[float, float, float, float] | None = None,
        category: str | None = None,
        limit: int = 500,
    ) -> FeatureCollection:
        feats: list[GeoJSONFeature] = []
        for p in self._places:
            if category and p.category != category:
                continue
            if bbox is not None:
                min_lon, min_lat, max_lon, max_lat = bbox
                if not (min_lon <= p.lon <= max_lon and min_lat <= p.lat <= max_lat):
                    continue
            feats.append(_to_place_feature(p))
            if len(feats) >= limit:
                break
        return FeatureCollection(features=feats)

    async def nearest_places(
        self,
        *,
        lon: float,
        lat: float,
        limit: int = 5,
        max_distance_meters: float | None = None,
        category: str | None = None,
    ) -> list[NearestPlaceHit]:
        scored: list[tuple[float, _PlaceRow]] = []
        for p in self._places:
            if category and p.category != category:
                continue
            dist = haversine_meters(lon, lat, p.lon, p.lat)
            if max_distance_meters is not None and dist > max_distance_meters:
                continue
            scored.append((dist, p))
        scored.sort(key=lambda item: item[0])
        return [
            NearestPlaceHit(
                id=p.id,
                name=p.name,
                category=p.category,
                lon=p.lon,
                lat=p.lat,
                value=p.value,
                distance_meters=round(dist, 2),
                properties=p.properties,
            )
            for dist, p in scored[:limit]
        ]

    async def within_radius(
        self,
        *,
        lon: float,
        lat: float,
        radius_meters: float,
        category: str | None = None,
    ) -> FeatureCollection:
        hits = await self.nearest_places(
            lon=lon,
            lat=lat,
            limit=10_000,
            max_distance_meters=radius_meters,
            category=category,
        )
        features = [
            GeoJSONFeature(
                id=h.id,
                geometry=PointGeometry(coordinates=[h.lon, h.lat]),
                properties={
                    "name": h.name,
                    "category": h.category,
                    "value": h.value,
                    "distance_meters": h.distance_meters,
                    **h.properties,
                },
            )
            for h in hits
        ]
        return FeatureCollection(features=features)

    async def add_zone(self, zone: ZoneCreate) -> GeoJSONFeature:
        row = _ZoneRow(
            id=uuid4().hex,
            name=zone.name,
            coordinates=zone.coordinates,
            properties=dict(zone.properties),
        )
        self._zones.append(row)
        return _to_zone_feature(row)

    async def aggregate_polygon(
        self,
        coordinates: list[list[list[float]]],
        *,
        category: str | None = None,
    ) -> PolygonAggregationResult:
        matched = [
            p
            for p in self._places
            if (category is None or p.category == category)
            and point_in_polygon(p.lon, p.lat, coordinates)
        ]
        if not matched:
            return PolygonAggregationResult(point_count=0, total_value=0.0, avg_value=0.0)
        vals = [p.value for p in matched]
        by_cat: dict[str, int] = {}
        for p in matched:
            by_cat[p.category] = by_cat.get(p.category, 0) + 1
        return PolygonAggregationResult(
            point_count=len(matched),
            total_value=round(sum(vals), 4),
            avg_value=round(sum(vals) / len(vals), 4),
            min_value=min(vals),
            max_value=max(vals),
            by_category=by_cat,
        )

    async def aggregate_by_zones(self) -> list[ZoneAggregationItem]:
        results: list[ZoneAggregationItem] = []
        for z in self._zones:
            agg = await self.aggregate_polygon(z.coordinates)
            results.append(
                ZoneAggregationItem(
                    zone_id=z.id,
                    zone_name=z.name,
                    point_count=agg.point_count,
                    total_value=agg.total_value,
                    avg_value=agg.avg_value,
                )
            )
        return results


class PostGISStore:
    """PostgreSQL + PostGIS spatial store using GIST indexes and geography/geometry operators."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    async def initialize(self) -> None:
        async with await psycopg.AsyncConnection.connect(self.dsn, autocommit=True) as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS postgis")
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS geo_places (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    value DOUBLE PRECISION NOT NULL DEFAULT 1.0,
                    properties JSONB NOT NULL DEFAULT '{}'::jsonb,
                    geom GEOMETRY(Point, 4326) NOT NULL
                )
                """
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_geo_places_geom ON geo_places USING GIST (geom)"
            )
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS geo_zones (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    properties JSONB NOT NULL DEFAULT '{}'::jsonb,
                    geom GEOMETRY(Polygon, 4326) NOT NULL
                )
                """
            )
            await conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_geo_zones_geom ON geo_zones USING GIST (geom)"
            )

    async def ping(self) -> bool:
        async with await psycopg.AsyncConnection.connect(self.dsn) as conn:
            cur = await conn.execute("SELECT PostGIS_Version()")
            row = await cur.fetchone()
            return row is not None and bool(row[0])

    async def add_place(self, place: PlaceCreate) -> GeoJSONFeature:
        pid = uuid4().hex
        async with await psycopg.AsyncConnection.connect(self.dsn, autocommit=True) as conn:
            await conn.execute(
                """
                INSERT INTO geo_places (id, name, category, value, properties, geom)
                VALUES (%s, %s, %s, %s, %s::jsonb, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                """,
                (
                    pid,
                    place.name,
                    place.category,
                    place.value,
                    json.dumps(place.properties),
                    place.lon,
                    place.lat,
                ),
            )
        return GeoJSONFeature(
            id=pid,
            geometry=PointGeometry(coordinates=[place.lon, place.lat]),
            properties={
                "name": place.name,
                "category": place.category,
                "value": place.value,
                **place.properties,
            },
        )

    async def query_places(
        self,
        *,
        bbox: tuple[float, float, float, float] | None = None,
        category: str | None = None,
        limit: int = 500,
    ) -> FeatureCollection:
        clauses = ["TRUE"]
        params: list[Any] = []
        if category:
            clauses.append("category = %s")
            params.append(category)
        if bbox is not None:
            clauses.append("ST_Intersects(geom, ST_MakeEnvelope(%s, %s, %s, %s, 4326))")
            params.extend(bbox)
        params.append(limit)
        where_sql = " AND ".join(clauses)

        async with await psycopg.AsyncConnection.connect(self.dsn, row_factory=dict_row) as conn:
            cur = await conn.execute(
                f"""
                SELECT id, name, category, value, properties,
                       ST_X(geom) AS lon, ST_Y(geom) AS lat
                FROM geo_places
                WHERE {where_sql}
                LIMIT %s
                """,
                params,
            )
            rows = await cur.fetchall()
        features = [
            GeoJSONFeature(
                id=r["id"],
                geometry=PointGeometry(coordinates=[float(r["lon"]), float(r["lat"])]),
                properties={
                    "name": r["name"],
                    "category": r["category"],
                    "value": float(r["value"]),
                    **dict(r["properties"] or {}),
                },
            )
            for r in rows
        ]
        return FeatureCollection(features=features)

    async def nearest_places(
        self,
        *,
        lon: float,
        lat: float,
        limit: int = 5,
        max_distance_meters: float | None = None,
        category: str | None = None,
    ) -> list[NearestPlaceHit]:
        clauses = ["TRUE"]
        params: list[Any] = [lon, lat]
        if category:
            clauses.append("category = %s")
            params.append(category)
        if max_distance_meters is not None:
            clauses.append(
                "ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s)"
            )
            params.extend([lon, lat, max_distance_meters])
        params.extend([lon, lat, limit])
        where_sql = " AND ".join(clauses)

        async with await psycopg.AsyncConnection.connect(self.dsn, row_factory=dict_row) as conn:
            cur = await conn.execute(
                f"""
                SELECT
                    id, name, category, value, properties,
                    ST_X(geom) AS lon, ST_Y(geom) AS lat,
                    ST_Distance(
                        geom::geography,
                        ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography
                    ) AS dist_m
                FROM geo_places
                WHERE {where_sql}
                ORDER BY geom <-> ST_SetSRID(ST_MakePoint(%s, %s), 4326)
                LIMIT %s
                """,
                params,
            )
            rows = await cur.fetchall()
        return [
            NearestPlaceHit(
                id=r["id"],
                name=r["name"],
                category=r["category"],
                lon=float(r["lon"]),
                lat=float(r["lat"]),
                value=float(r["value"]),
                distance_meters=round(float(r["dist_m"]), 2),
                properties=dict(r["properties"] or {}),
            )
            for r in rows
        ]

    async def within_radius(
        self,
        *,
        lon: float,
        lat: float,
        radius_meters: float,
        category: str | None = None,
    ) -> FeatureCollection:
        hits = await self.nearest_places(
            lon=lon,
            lat=lat,
            limit=10_000,
            max_distance_meters=radius_meters,
            category=category,
        )
        return FeatureCollection(
            features=[
                GeoJSONFeature(
                    id=h.id,
                    geometry=PointGeometry(coordinates=[h.lon, h.lat]),
                    properties={
                        "name": h.name,
                        "category": h.category,
                        "value": h.value,
                        "distance_meters": h.distance_meters,
                        **h.properties,
                    },
                )
                for h in hits
            ]
        )

    async def add_zone(self, zone: ZoneCreate) -> GeoJSONFeature:
        zid = uuid4().hex
        geojson_poly = json.dumps({"type": "Polygon", "coordinates": zone.coordinates})
        async with await psycopg.AsyncConnection.connect(self.dsn, autocommit=True) as conn:
            await conn.execute(
                """
                INSERT INTO geo_zones (id, name, properties, geom)
                VALUES (%s, %s, %s::jsonb, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))
                """,
                (zid, zone.name, json.dumps(zone.properties), geojson_poly),
            )
        return GeoJSONFeature(
            id=zid,
            geometry=PolygonGeometry(coordinates=zone.coordinates),
            properties={"name": zone.name, **zone.properties},
        )

    async def aggregate_polygon(
        self,
        coordinates: list[list[list[float]]],
        *,
        category: str | None = None,
    ) -> PolygonAggregationResult:
        geojson_poly = json.dumps({"type": "Polygon", "coordinates": coordinates})
        cat_clause = "AND category = %s" if category else ""
        params: list[Any] = [geojson_poly]
        if category:
            params.append(category)

        async with await psycopg.AsyncConnection.connect(self.dsn, row_factory=dict_row) as conn:
            cur = await conn.execute(
                f"""
                SELECT
                    COUNT(*)::int AS cnt,
                    COALESCE(SUM(value), 0)::double precision AS total,
                    COALESCE(AVG(value), 0)::double precision AS avg_val,
                    MIN(value)::double precision AS min_val,
                    MAX(value)::double precision AS max_val
                FROM geo_places
                WHERE ST_Within(geom, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))
                {cat_clause}
                """,
                params,
            )
            agg = await cur.fetchone()
            cat_cur = await conn.execute(
                f"""
                SELECT category, COUNT(*)::int AS cnt
                FROM geo_places
                WHERE ST_Within(geom, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))
                {cat_clause}
                GROUP BY category
                """,
                params,
            )
            cat_rows = await cat_cur.fetchall()

        if not agg or agg["cnt"] == 0:
            return PolygonAggregationResult(point_count=0, total_value=0.0, avg_value=0.0)
        return PolygonAggregationResult(
            point_count=int(agg["cnt"]),
            total_value=round(float(agg["total"]), 4),
            avg_value=round(float(agg["avg_val"]), 4),
            min_value=float(agg["min_val"]) if agg["min_val"] is not None else None,
            max_value=float(agg["max_val"]) if agg["max_val"] is not None else None,
            by_category={r["category"]: int(r["cnt"]) for r in cat_rows},
        )

    async def aggregate_by_zones(self) -> list[ZoneAggregationItem]:
        async with await psycopg.AsyncConnection.connect(self.dsn, row_factory=dict_row) as conn:
            cur = await conn.execute(
                """
                SELECT
                    z.id AS zone_id,
                    z.name AS zone_name,
                    COUNT(p.id)::int AS point_count,
                    COALESCE(SUM(p.value), 0)::double precision AS total_value,
                    COALESCE(AVG(p.value), 0)::double precision AS avg_value
                FROM geo_zones z
                LEFT JOIN geo_places p ON ST_Within(p.geom, z.geom)
                GROUP BY z.id, z.name
                ORDER BY z.name ASC
                """
            )
            rows = await cur.fetchall()
        return [
            ZoneAggregationItem(
                zone_id=r["zone_id"],
                zone_name=r["zone_name"],
                point_count=int(r["point_count"]),
                total_value=round(float(r["total_value"]), 4),
                avg_value=round(float(r["avg_value"]), 4),
            )
            for r in rows
        ]
