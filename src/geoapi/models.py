"""Pydantic v2 GeoJSON and geospatial analytics models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PlaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    lon: float = Field(ge=-180.0, le=180.0)
    lat: float = Field(ge=-90.0, le=90.0)
    value: float = Field(default=1.0)
    properties: dict[str, Any] = Field(default_factory=dict)


class PointGeometry(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: list[float]


class PolygonGeometry(BaseModel):
    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]]


class GeoJSONFeature(BaseModel):
    type: Literal["Feature"] = "Feature"
    id: str
    geometry: PointGeometry | PolygonGeometry
    properties: dict[str, Any]


class FeatureCollection(BaseModel):
    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[GeoJSONFeature]


class NearestPlaceHit(BaseModel):
    id: str
    name: str
    category: str
    lon: float
    lat: float
    value: float
    distance_meters: float
    properties: dict[str, Any] = Field(default_factory=dict)


class ZoneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    coordinates: list[list[list[float]]] = Field(min_length=1)
    properties: dict[str, Any] = Field(default_factory=dict)


class PolygonAggregationRequest(BaseModel):
    coordinates: list[list[list[float]]] = Field(min_length=1)
    category: str | None = None


class PolygonAggregationResult(BaseModel):
    point_count: int
    total_value: float
    avg_value: float
    min_value: float | None = None
    max_value: float | None = None
    by_category: dict[str, int] = Field(default_factory=dict)


class ZoneAggregationItem(BaseModel):
    zone_id: str
    zone_name: str
    point_count: int
    total_value: float
    avg_value: float
