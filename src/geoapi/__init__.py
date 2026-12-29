"""Geospatial analytics REST API backed by PostGIS or an in-memory spatial engine."""

from geoapi.api import create_app
from geoapi.config import Settings
from geoapi.geometry import haversine_meters, point_in_polygon, tile_to_bbox
from geoapi.store import GeoStore, InMemoryGeoStore, PostGISStore

__all__ = [
    "GeoStore",
    "InMemoryGeoStore",
    "PostGISStore",
    "Settings",
    "create_app",
    "haversine_meters",
    "point_in_polygon",
    "tile_to_bbox",
]
