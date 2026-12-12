import type { LatLng, RouteComparison, RouteOption, TripPoint } from "../types";

interface ApiRoute {
  geometry: {
    type: "LineString";
    coordinates: [longitude: number, latitude: number][];
  };
  distanceM: number;
  durationS: number;
  score: number;
  factors: {
    floodExposure: number;
    heatExposure: number;
    distancePenalty: number;
  };
}

interface ApiComparison {
  routes: {
    fastest: ApiRoute;
    safer: ApiRoute;
  };
  explanation: RouteComparison["explanation"];
  dataStatus: RouteComparison["dataStatus"];
  notice?: string;
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "");

export async function compareRoutes(
  origin: TripPoint,
  destination: TripPoint,
): Promise<RouteComparison> {
  if (!apiBaseUrl) {
    return createDemoComparison(origin.position, destination.position);
  }

  const response = await fetch(`${apiBaseUrl}/api/v1/routes/compare`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      origin: { lat: origin.position[0], lon: origin.position[1] },
      destination: { lat: destination.position[0], lon: destination.position[1] },
      mode: "walking",
    }),
  });

  if (!response.ok) {
    throw new Error(`Route comparison failed (${response.status}).`);
  }

  const result = (await response.json()) as ApiComparison;
  return {
    ...result,
    routes: {
      fastest: fromApiRoute("fastest", "Fastest Route", result.routes.fastest),
      safer: fromApiRoute("safer", "Safer Route", result.routes.safer),
    },
  };
}

function fromApiRoute(
  id: RouteOption["id"],
  name: RouteOption["name"],
  route: ApiRoute,
): RouteOption {
  return {
    id,
    name,
    geometry: route.geometry.coordinates.map(([longitude, latitude]) => [
      latitude,
      longitude,
    ]),
    distanceM: route.distanceM,
    durationS: route.durationS,
    score: route.score,
    factors: route.factors,
  };
}

function createDemoComparison(
  origin: LatLng,
  destination: LatLng,
): RouteComparison {
  const directDistanceM = haversineDistance(origin, destination);
  const middle: LatLng = [
    (origin[0] + destination[0]) / 2,
    (origin[1] + destination[1]) / 2,
  ];
  const fastestDistanceM = Math.max(100, Math.round(directDistanceM * 1.2));
  const saferDistanceM = Math.round(fastestDistanceM * 1.18);
  const fastest: RouteOption = {
    id: "fastest",
    name: "Fastest Route",
    geometry: [origin, destination],
    distanceM: fastestDistanceM,
    durationS: Math.round(fastestDistanceM / 1.2),
    score: 62,
    factors: {
      floodExposure: 0.7,
      heatExposure: 0.4,
      distancePenalty: 0,
    },
  };
  const safer: RouteOption = {
    id: "safer",
    name: "Safer Route",
    geometry: [
      origin,
      [middle[0] + 0.003, middle[1] - 0.002],
      [middle[0] + 0.002, middle[1] + 0.002],
      destination,
    ],
    distanceM: saferDistanceM,
    durationS: Math.round(saferDistanceM / 1.2),
    score: 35,
    factors: {
      floodExposure: 0.2,
      heatExposure: 0.3,
      distancePenalty: 0.36,
    },
  };

  return {
    routes: { fastest, safer },
    explanation: {
      text: "The safer route is illustrative. Its sample score assumes lower flood and heat exposure, with a modest distance trade-off.",
      generatedBy: "template",
    },
    dataStatus: "sample",
    notice: "Illustrative routes and scores; connect the backend for calculated route results.",
  };
}

function haversineDistance([lat1, lon1]: LatLng, [lat2, lon2]: LatLng): number {
  const toRadians = (degrees: number) => (degrees * Math.PI) / 180;
  const earthRadiusM = 6_371_000;
  const deltaLat = toRadians(lat2 - lat1);
  const deltaLon = toRadians(lon2 - lon1);
  const a =
    Math.sin(deltaLat / 2) ** 2 +
    Math.cos(toRadians(lat1)) *
      Math.cos(toRadians(lat2)) *
      Math.sin(deltaLon / 2) ** 2;
  return earthRadiusM * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}
