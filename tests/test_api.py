"""End-to-end tests for places, nearest-neighbour, XYZ tiles, zones, and polygon aggregation."""

from __future__ import annotations

import httpx

from geoapi.api import create_app
from geoapi.store import InMemoryGeoStore


async def test_spatial_endpoints_end_to_end() -> None:
    app = create_app(store=InMemoryGeoStore())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        assert (await client.get("/health")).status_code == 200

        # Add three places in Dhaka & Khulna
        p1 = await client.post(
            "/api/v1/places",
            json={
                "name": "Gulshan Clinic",
                "category": "clinic",
                "lon": 90.4152,
                "lat": 23.7925,
                "value": 120.0,
            },
        )
        assert p1.status_code == 201

        await client.post(
            "/api/v1/places",
            json={
                "name": "Dhanmondi Clinic",
                "category": "clinic",
                "lon": 90.3752,
                "lat": 23.7461,
                "value": 80.0,
            },
        )
        await client.post(
            "/api/v1/places",
            json={
                "name": "Khulna Port Hub",
                "category": "hub",
                "lon": 89.5644,
                "lat": 22.8150,
                "value": 500.0,
            },
        )

        # Nearest-neighbour query near Gulshan
        knn = await client.get(
            "/api/v1/places/nearest",
            params={"lon": 90.4125, "lat": 23.7950, "limit": 2},
        )
        assert knn.status_code == 200
        hits = knn.json()
        assert len(hits) == 2
        assert hits[0]["name"] == "Gulshan Clinic"
        assert hits[0]["distance_meters"] < hits[1]["distance_meters"]

        # Within-radius query (10 km around central Dhaka)
        rad = await client.get(
            "/api/v1/places/within-radius",
            params={"lon": 90.40, "lat": 23.77, "radius_meters": 10_000},
        )
        assert rad.status_code == 200
        assert len(rad.json()["features"]) == 2

        # World XYZ tile 0/0/0 returns all 3 features as application/geo+json
        tile = await client.get("/api/v1/tiles/0/0/0.geojson")
        assert tile.status_code == 200
        assert tile.headers["content-type"].startswith("application/geo+json")
        assert len(tile.json()["features"]) == 3

        # Create Dhaka zone polygon and aggregate
        dhaka_box = [
            [[90.30, 23.70], [90.50, 23.70], [90.50, 23.90], [90.30, 23.90], [90.30, 23.70]]
        ]
        z_res = await client.post(
            "/api/v1/zones", json={"name": "Dhaka Metro", "coordinates": dhaka_box}
        )
        assert z_res.status_code == 201

        z_agg = await client.get("/api/v1/zones/aggregate")
        assert z_agg.status_code == 200
        assert z_agg.json()[0]["point_count"] == 2
        assert z_agg.json()[0]["total_value"] == 200.0

        # Ad-hoc polygon aggregation
        p_agg = await client.post(
            "/api/v1/analytics/polygon-aggregate",
            json={"coordinates": dhaka_box, "category": "clinic"},
        )
        assert p_agg.status_code == 200
        body = p_agg.json()
        assert body["point_count"] == 2
        assert body["avg_value"] == 100.0
        assert body["by_category"] == {"clinic": 2}
