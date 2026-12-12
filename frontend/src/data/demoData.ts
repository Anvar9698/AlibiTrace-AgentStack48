import type { PointLayer, PolygonLayer } from "../types";

export const demoFloodZones: PolygonLayer = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      id: "sample-flood-zone-1",
      properties: {
        name: "Illustrative flood-risk area",
        riskLevel: 3,
        source: "CityShield demo data",
        dataStatus: "sample",
      },
      geometry: {
        type: "Polygon",
        coordinates: [[
          [101.696, 3.145],
          [101.703, 3.145],
          [101.703, 3.151],
          [101.696, 3.151],
          [101.696, 3.145],
        ]],
      },
    },
  ],
};

export const demoShadeAreas: PolygonLayer = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      id: "sample-shade-area-1",
      properties: {
        name: "Illustrative green/shade proxy",
        shadeType: "green-space proxy",
        source: "CityShield demo data",
        dataStatus: "sample",
      },
      geometry: {
        type: "Polygon",
        coordinates: [[
          [101.706, 3.151],
          [101.712, 3.151],
          [101.712, 3.157],
          [101.706, 3.157],
          [101.706, 3.151],
        ]],
      },
    },
  ],
};

export const demoShelters: PointLayer = {
  type: "FeatureCollection",
  features: [
    {
      type: "Feature",
      id: "sample-shelter-1",
      properties: {
        name: "Example nearby shelter",
        shelterType: "public building (illustrative)",
        source: "CityShield demo data",
        dataStatus: "sample",
        verified: false,
      },
      geometry: {
        type: "Point",
        coordinates: [101.704, 3.149],
      },
    },
  ],
};

export const demoDataUpdatedAt = "Demo layer — not live data";
