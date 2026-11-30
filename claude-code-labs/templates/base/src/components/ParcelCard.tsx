import React from "react";
import { Button } from "./Button";
import { Parcel } from "../types";

export function ParcelCard({ parcel, onTrack }: { parcel: Parcel; onTrack: () => void }) {
  return (
    <div className="parcel-card">
      <h3>{parcel.id}</h3>
      <Button kind="secondary" onClick={onTrack}>Track</Button>
    </div>
  );
}
