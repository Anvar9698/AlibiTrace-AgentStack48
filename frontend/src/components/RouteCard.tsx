import type { RouteOption } from "../types";

interface RouteCardProps {
  route: RouteOption;
  selected: boolean;
  onSelect: () => void;
}

function formatDuration(seconds: number): string {
  const minutes = Math.max(1, Math.round(seconds / 60));
  return `${minutes} min`;
}

function formatDistance(meters: number): string {
  return meters >= 1000
    ? `${(meters / 1000).toFixed(1)} km`
    : `${Math.round(meters)} m`;
}

function exposureLabel(value: number): string {
  if (value >= 0.65) return "Higher";
  if (value >= 0.35) return "Moderate";
  return "Lower";
}

export default function RouteCard({ route, selected, onSelect }: RouteCardProps) {
  return (
    <button
      className={`route-card route-card--${route.id}${selected ? " route-card--selected" : ""}`}
      onClick={onSelect}
      aria-pressed={selected}
      type="button"
    >
      <span className="route-card__topline">
        <span className={`route-indicator route-indicator--${route.id}`} />
        <span className="route-card__name">{route.name}</span>
        <span className="route-card__score">{route.score}<small>/100</small></span>
      </span>
      <span className="route-card__meta">
        {formatDuration(route.durationS)} <span aria-hidden="true">·</span> {formatDistance(route.distanceM)}
      </span>
      <span className="route-card__factors">
        <span>Flood <b>{exposureLabel(route.factors.floodExposure)}</b></span>
        <span>Heat <b>{exposureLabel(route.factors.heatExposure)}</b></span>
      </span>
    </button>
  );
}
