"""Integration tests against a real PostgreSQL + PostGIS 16-3.4 database (runs in CI)."""

from __future__ import annotations

import os

import pytest

from geoapi.models import PlaceCreate, ZoneCreate
from geoapi.store import PostGISStore

TEST_POSTGIS_DSN = os.getenv("TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_POSTGIS_DSN, reason="TEST_DATABASE_URL not configured")
async def test_postgis_spatial_queries_and_aggregation() -> None:
    assert TEST_POSTGIS_DSN is not None
    store = PostGISStore(TEST_POSTGIS_DSN)
    await store.initialize()
    assert await store.ping() is True

    await store.add_place(
        PlaceCreate(name="Sensor A", category="air", lon=90.415, lat=23.792, value=42.0)
    )
    await store.add_place(
        PlaceCreate(name="Sensor B", category="air", lon=90.380, lat=23.750, value=58.0)
    )
    await store.add_place(
        PlaceCreate(name="Sensor C", category="water", lon=89.560, lat=22.820, value=10.0)
    )

    knn = await store.nearest_places(lon=90.414, lat=23.791, limit=2)
    assert len(knn) == 2
    assert knn[0].name == "Sensor A"
    assert knn[0].distance_meters < 500.0

    dhaka_poly = [[[90.30, 23.70], [90.50, 23.70], [90.50, 23.90], [90.30, 23.90], [90.30, 23.70]]]
    await store.add_zone(ZoneCreate(name="Dhaka Zone", coordinates=dhaka_poly))

    poly_agg = await store.aggregate_polygon(dhaka_poly, category="air")
    assert poly_agg.point_count >= 2
    assert poly_agg.total_value >= 100.0

    zone_aggs = await store.aggregate_by_zones()
    assert any(z.zone_name == "Dhaka Zone" and z.point_count >= 2 for z in zone_aggs)
