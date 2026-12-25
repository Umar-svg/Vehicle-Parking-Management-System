import type { SlotCountsOut } from "../types/vpms";

const states = ["available", "reserved", "occupied", "inactive"] as const;

export function Capacity({counts}: {counts: SlotCountsOut}) {
  return <div className="capacity" aria-hidden="true">
    {states.map(state => counts[state] > 0 &&
      <i key={state} className={state} style={{flexGrow: counts[state]}} />)}
  </div>;
}

export function Availability({counts}: {counts: SlotCountsOut}) {
  const pct = counts.total ? Math.round(100 * counts.available / counts.total) : null;
  return <div className="availability">
    <div className="gauge">
      <svg viewBox="0 0 120 120" aria-hidden="true">
        <circle cx="60" cy="60" r="51" />
        <circle cx="60" cy="60" r="51" pathLength="100" strokeDasharray={`${pct ?? 0} 100`}/>
      </svg>
      <strong>{pct === null ? "—" : pct + "%"}</strong><span>Available</span>
    </div>
    <div className="key">
      {states.map(state => <div key={state}><i className={state}/><span>{state}</span><b>{counts[state]}</b></div>)}
    </div>
  </div>;
}
