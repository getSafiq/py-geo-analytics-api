"""Geodesic distance, Web Mercator XYZ tile bounds, and point-in-polygon math."""

from __future__ import annotations

import math

EARTH_RADIUS_METERS = 6_371_008.8


def haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 points."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_METERS * math.asin(min(1.0, math.sqrt(a)))


def tile_to_bbox(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    """Convert XYZ slippy map tile coordinates to WGS84 (min_lon, min_lat, max_lon, max_lat)."""
    if z < 0 or z > 22:
        raise ValueError("Zoom level z must be between 0 and 22")
    n = 2**z
    if x < 0 or x >= n or y < 0 or y >= n:
        raise ValueError(f"Tile coordinates ({x}, {y}) out of bounds for zoom {z}")

    def _tile_lat(ty: int) -> float:
        lat_rad = math.atan(math.sinh(math.pi * (1.0 - 2.0 * ty / n)))
        return math.degrees(lat_rad)

    min_lon = x / n * 360.0 - 180.0
    max_lon = (x + 1) / n * 360.0 - 180.0
    max_lat = _tile_lat(y)
    min_lat = _tile_lat(y + 1)
    return (min_lon, min_lat, max_lon, max_lat)


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    """Ray-casting point-in-ring test for a closed or open linear ring."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) + 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lon: float, lat: float, coordinates: list[list[list[float]]]) -> bool:
    """Test whether (lon, lat) lies inside a GeoJSON Polygon (outer ring minus holes)."""
    if not coordinates:
        return False
    if not point_in_ring(lon, lat, coordinates[0]):
        return False
    return not any(point_in_ring(lon, lat, hole) for hole in coordinates[1:])
