"""Unit tests for geodesic distance, XYZ tile bounds, and point-in-polygon math."""

from __future__ import annotations

import pytest

from geoapi.geometry import haversine_meters, point_in_polygon, tile_to_bbox


def test_haversine_dhaka_to_khulna() -> None:
    # Dhaka (90.4125, 23.8103) to Khulna (89.5403, 22.8456) ~ 139 km
    dist = haversine_meters(90.4125, 23.8103, 89.5403, 22.8456)
    assert 130_000 < dist < 145_000
    assert haversine_meters(90.4, 23.8, 90.4, 23.8) == 0.0


def test_tile_to_bbox_world_and_bounds() -> None:
    min_lon, min_lat, max_lon, max_lat = tile_to_bbox(0, 0, 0)
    assert min_lon == -180.0 and max_lon == 180.0
    assert min_lat < -85.0 and max_lat > 85.0

    with pytest.raises(ValueError):
        tile_to_bbox(2, 4, 0)


def test_point_in_polygon_with_hole() -> None:
    outer = [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0], [0.0, 0.0]]
    hole = [[3.0, 3.0], [7.0, 3.0], [7.0, 7.0], [3.0, 7.0], [3.0, 3.0]]
    poly = [outer, hole]
    assert point_in_polygon(1.0, 1.0, poly) is True
    assert point_in_polygon(5.0, 5.0, poly) is False
    assert point_in_polygon(12.0, 5.0, poly) is False
