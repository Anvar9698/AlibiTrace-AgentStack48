interface DataNoticeProps {
  notice?: string;
  dataStatus: "sample" | "verified" | "mixed";
}

export default function DataNotice({ notice, dataStatus }: DataNoticeProps) {
  return (
    <section className="data-notice" aria-label="Prototype and data notice">
      <div className="notice-icon" aria-hidden="true">i</div>
      <div>
        <p className="data-notice__title">
          {dataStatus === "sample" ? "Prototype · sample data" : "Prototype · estimated data"}
        </p>
        <p>{notice ?? "Risk scores are estimates, not official warnings or guarantees of safety."}</p>
        <p className="data-notice__source">
          Map tiles © OpenStreetMap contributors · Risk layers: CityShield demo GeoJSON
        </p>
      </div>
    </section>
  );
}
