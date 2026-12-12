import { circleMarker } from "leaflet";
import { CircleMarker, GeoJSON, MapContainer, Polyline, TileLayer, useMapEvents } from "react-leaflet";
import type { Feature, Point } from "geojson";
import type { LatLng, MapLayers, TripPoint } from "../types";
import { demoFloodZones, demoShadeAreas, demoShelters } from "../data/demoData";

interface CityMapProps {
  origin: TripPoint;
  destination: TripPoint;
  selecting: "origin" | "destination" | null;
  layers: MapLayers;
  fastestRoute: LatLng[];
  saferRoute: LatLng[];
  selectedRoute: "fastest" | "safer";
  onMapPick: (position: LatLng) => void;
}

function MapPicker({
  selecting,
  onMapPick,
}: Pick<CityMapProps, "selecting" | "onMapPick">) {
  useMapEvents({
    click(event) {
      if (selecting) {
        onMapPick([event.latlng.lat, event.latlng.lng]);
      }
    },
  });
  return null;
}

export default function CityMap({
  origin,
  destination,
  selecting,
  layers,
  fastestRoute,
  saferRoute,
  selectedRoute,
  onMapPick,
}: CityMapProps) {
  return (
    <MapContainer
      center={[3.148, 101.704]}
      zoom={14}
      scrollWheelZoom
      className={`city-map${selecting ? " city-map--picking" : ""}`}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <MapPicker selecting={selecting} onMapPick={onMapPick} />

      {layers.floodZones && (
        <GeoJSON
          data={demoFloodZones}
          style={{ color: "#d84b4b", weight: 2, fillColor: "#ed6a5a", fillOpacity: 0.24 }}
        />
      )}
      {layers.shadeAreas && (
        <GeoJSON
          data={demoShadeAreas}
          style={{ color: "#36866f", weight: 2, fillColor: "#58a98d", fillOpacity: 0.24 }}
        />
      )}
      {layers.shelters && (
        <GeoJSON
          data={demoShelters}
          pointToLayer={(_feature: Feature<Point>, latlng) =>
            circleMarker(latlng, {
              radius: 8,
              color: "#fff",
              weight: 2,
              fillColor: "#4078d0",
              fillOpacity: 1,
            })
          }
          onEachFeature={(feature, layer) => {
            const name = feature.properties?.name;
            if (typeof name === "string") {
              layer.bindPopup(`<strong>${name}</strong><br/>Sample location; not verified.`);
            }
          }}
        />
      )}

      <Polyline
        positions={fastestRoute}
        pathOptions={{
          color: selectedRoute === "fastest" ? "#2864dc" : "#7c9fe5",
          weight: selectedRoute === "fastest" ? 6 : 4,
          opacity: selectedRoute === "fastest" ? 0.95 : 0.58,
          dashArray: selectedRoute === "fastest" ? undefined : "8 8",
        }}
      />
      <Polyline
        positions={saferRoute}
        pathOptions={{
          color: selectedRoute === "safer" ? "#16836b" : "#63aa99",
          weight: selectedRoute === "safer" ? 6 : 4,
          opacity: selectedRoute === "safer" ? 0.95 : 0.58,
          dashArray: selectedRoute === "safer" ? undefined : "8 8",
        }}
      />

      <CircleMarker
        center={origin.position}
        radius={9}
        pathOptions={{ color: "#fff", weight: 3, fillColor: "#2864dc", fillOpacity: 1 }}
      />
      <CircleMarker
        center={destination.position}
        radius={9}
        pathOptions={{ color: "#fff", weight: 3, fillColor: "#e07042", fillOpacity: 1 }}
      />
    </MapContainer>
  );
}
