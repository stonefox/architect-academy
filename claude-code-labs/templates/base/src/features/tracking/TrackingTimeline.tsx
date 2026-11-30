import React from "react";
import { Button } from "../../components/Button";

export function TrackingTimeline({ events, onRefresh }: { events: string[]; onRefresh: () => void }) {
  return (
    <section>
      <ul>{events.map((e) => <li key={e}>{e}</li>)}</ul>
      <Button kind="secondary" onClick={onRefresh}>Refresh</Button>
    </section>
  );
}
