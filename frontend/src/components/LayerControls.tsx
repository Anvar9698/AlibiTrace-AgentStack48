import type { MapLayers } from "../types";

interface LayerControlsProps {
  layers: MapLayers;
  onChange: (layer: keyof MapLayers, checked: boolean) => void;
}

const layerLabels: { key: keyof MapLayers; label: string; color: string }[] = [
  { key: "floodZones", label: "Flood zones", color: "flood" },
  { key: "shadeAreas", label: "Shade areas (proxy)", color: "shade" },
  { key: "shelters", label: "Nearby shelters", color: "shelter" },
];

export default function LayerControls({ layers, onChange }: LayerControlsProps) {
  return (
    <section className="sidebar-section" aria-labelledby="layers-heading">
      <div className="section-heading">
        <div>
          <p className="eyebrow">MAP DISPLAY</p>
          <h2 id="layers-heading">Layers</h2>
        </div>
      </div>
      <div className="layer-list">
        {layerLabels.map(({ key, label, color }) => (
          <label className="layer-toggle" key={key}>
            <span className={`layer-swatch layer-swatch--${color}`} aria-hidden="true" />
            <span>{label}</span>
            <input
              type="checkbox"
              checked={layers[key]}
              onChange={(event) => onChange(key, event.target.checked)}
            />
          </label>
        ))}
      </div>
    </section>
  );
}
