import type { FeatureCollection, Point, Polygon } from "geojson";

export type LatLng = [latitude: number, longitude: number];

export interface LayerProperties {
  name: string;
  source: string;
  dataStatus: "sample" | "verified";
  riskLevel?: number;
  shadeType?: string;
  shelterType?: string;
  verified?: boolean;
}

export type PolygonLayer = FeatureCollection<Polygon, LayerProperties>;
export type PointLayer = FeatureCollection<Point, LayerProperties>;

export interface RouteFactors {
  floodExposure: number;
  heatExposure: number;
  distancePenalty: number;
}

export interface RouteOption {
  id: "fastest" | "safer";
  name: "Fastest Route" | "Safer Route";
  geometry: LatLng[];
  distanceM: number;
  durationS: number;
  score: number;
  factors: RouteFactors;
}

export interface RouteComparison {
  routes: {
    fastest: RouteOption;
    safer: RouteOption;
  };
  explanation: {
    text: string;
    generatedBy: "template" | "ai";
  };
  dataStatus: "sample" | "verified" | "mixed";
  notice?: string;
}

export interface MapLayers {
  floodZones: boolean;
  shadeAreas: boolean;
  shelters: boolean;
}

export interface TripPoint {
  label: string;
  position: LatLng;
}
