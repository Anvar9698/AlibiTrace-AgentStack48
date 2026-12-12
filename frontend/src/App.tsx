import { useEffect, useState } from "react";
import CityMap from "./components/CityMap";
import DataNotice from "./components/DataNotice";
import LayerControls from "./components/LayerControls";
import RouteCard from "./components/RouteCard";
import { compareRoutes } from "./api/routes";
import { demoDataUpdatedAt } from "./data/demoData";
import type { MapLayers, RouteComparison, TripPoint } from "./types";

const initialOrigin: TripPoint = {
  label: "Demo origin",
  position: [3.1579, 101.7116],
};
const initialDestination: TripPoint = {
  label: "Demo destination",
  position: [3.1422, 101.6958],
};

const initialLayers: MapLayers = {
  floodZones: true,
  shadeAreas: true,
  shelters: true,
};

export default function App() {
  const [origin, setOrigin] = useState(initialOrigin);
  const [destination, setDestination] = useState(initialDestination);
  const [selecting, setSelecting] = useState<"origin" | "destination" | null>(null);
  const [layers, setLayers] = useState(initialLayers);
  const [selectedRoute, setSelectedRoute] = useState<"fastest" | "safer">("safer");
  const [comparison, setComparison] = useState<RouteComparison | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    compareRoutes(origin, destination)
      .then((result) => {
        if (active) setComparison(result);
      })
      .catch((cause: unknown) => {
        if (active) {
          setError(cause instanceof Error ? cause.message : "Could not compare routes.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [origin, destination]);

  function handleMapPick(position: [number, number]) {
    const point = {
      label: `${position[0].toFixed(4)}, ${position[1].toFixed(4)}`,
      position,
    };
    if (selecting === "origin") {
      setOrigin(point);
      setSelecting(null);
    } else if (selecting === "destination") {
      setDestination(point);
      setSelecting(null);
    }
  }

  function handleLayerChange(layer: keyof MapLayers, checked: boolean) {
    setLayers((current) => ({ ...current, [layer]: checked }));
  }

  const safestRoute = comparison?.routes.safer;
  const fastestRoute = comparison?.routes.fastest;

  return (
    <main className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="CityShield AI home">
          <span className="brand-mark" aria-hidden="true">C</span>
          <span>
            <strong>CityShield <span>AI</span></strong>
            <small>A clearer route through rain and heat</small>
          </span>
        </a>
        <div className="topbar-meta">
          <span className="location-pill"><span className="status-dot" /> Kuala Lumpur prototype</span>
          <span className="demo-pill">{comparison?.dataStatus === "verified" ? "Estimated" : "Demo mode"}</span>
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="sidebar-intro">
            <p className="eyebrow">WEATHER-AWARE WALKING</p>
            <h1>Choose your route with more context.</h1>
            <p>Compare the quickest option with an alternative that considers estimated weather exposure.</p>
          </div>

          <section className="sidebar-section trip-section" aria-labelledby="trip-heading">
            <div className="section-heading">
              <div>
                <p className="eyebrow">YOUR JOURNEY</p>
                <h2 id="trip-heading">Set your locations</h2>
              </div>
              <span className="step-badge">01</span>
            </div>
            <div className="location-inputs">
              <div className="location-row">
                <span className="location-pin location-pin--origin" aria-hidden="true" />
                <div className="location-copy">
                  <small>ORIGIN</small>
                  <span>{origin.label}</span>
                </div>
                <button
                  type="button"
                  className={`text-button${selecting === "origin" ? " text-button--active" : ""}`}
                  onClick={() => setSelecting(selecting === "origin" ? null : "origin")}
                >
                  {selecting === "origin" ? "Picking…" : "Pick"}
                </button>
              </div>
              <div className="route-connector" />
              <div className="location-row">
                <span className="location-pin location-pin--destination" aria-hidden="true" />
                <div className="location-copy">
                  <small>DESTINATION</small>
                  <span>{destination.label}</span>
                </div>
                <button
                  type="button"
                  className={`text-button${selecting === "destination" ? " text-button--active" : ""}`}
                  onClick={() => setSelecting(selecting === "destination" ? null : "destination")}
                >
                  {selecting === "destination" ? "Picking…" : "Pick"}
                </button>
              </div>
            </div>
            <p className={`map-prompt${selecting ? " map-prompt--active" : ""}`}>
              {selecting
                ? `Click the map to set your ${selecting}.`
                : "Select “Pick” and click on the map to change a location."}
            </p>
          </section>

          <LayerControls layers={layers} onChange={handleLayerChange} />

          <section className="sidebar-section routes-section" aria-labelledby="routes-heading">
            <div className="section-heading">
              <div>
                <p className="eyebrow">COMPARE OPTIONS</p>
                <h2 id="routes-heading">Two routes</h2>
              </div>
              <span className="step-badge">02</span>
            </div>
            {loading && <p className="inline-status">Updating route comparison…</p>}
            {error && <p className="inline-error" role="alert">{error}</p>}
            {comparison && (
              <>
                <div className="route-options">
                  <RouteCard
                    route={comparison.routes.fastest}
                    selected={selectedRoute === "fastest"}
                    onSelect={() => setSelectedRoute("fastest")}
                  />
                  <RouteCard
                    route={comparison.routes.safer}
                    selected={selectedRoute === "safer"}
                    onSelect={() => setSelectedRoute("safer")}
                  />
                </div>
                <div className="recommendation">
                  <span className="recommendation__spark" aria-hidden="true">✦</span>
                  <div>
                    <p className="recommendation__label">
                      Route note <span>{comparison.explanation.generatedBy === "ai" ? "AI summary" : "Demo explanation"}</span>
                    </p>
                    <p>{comparison.explanation.text}</p>
                  </div>
                </div>
              </>
            )}
            {!comparison && !loading && !error && (
              <p className="inline-status">Set both locations to compare routes.</p>
            )}
          </section>

          <DataNotice
            dataStatus={comparison?.dataStatus ?? "sample"}
            notice={comparison?.notice}
          />
        </aside>

        <section className="map-panel" aria-label="Interactive Kuala Lumpur map">
          <div className="map-toolbar">
            <div>
              <span className="map-toolbar__dot" />
              <span>Kuala Lumpur</span>
              <span className="map-toolbar__separator">/</span>
              <span className="map-toolbar__muted">Map view</span>
            </div>
            <span className="map-updated">{demoDataUpdatedAt}</span>
          </div>
          <CityMap
            origin={origin}
            destination={destination}
            selecting={selecting}
            layers={layers}
            fastestRoute={fastestRoute?.geometry ?? []}
            saferRoute={safestRoute?.geometry ?? []}
            selectedRoute={selectedRoute}
            onMapPick={handleMapPick}
          />
          <div className="map-legend" aria-label="Map legend">
            <span><i className="legend-line legend-line--fastest" /> Fastest</span>
            <span><i className="legend-line legend-line--safer" /> Safer</span>
            <span><i className="legend-area legend-area--flood" /> Flood zone</span>
            <span><i className="legend-area legend-area--shade" /> Shade proxy</span>
            <span><i className="legend-dot legend-dot--shelter" /> Shelter</span>
          </div>
          <div className="map-disclaimer">Illustrative routes and sample risk layers · Not for emergency navigation</div>
        </section>
      </div>
    </main>
  );
}
