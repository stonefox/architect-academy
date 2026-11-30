import { Parcel } from "../types";

const PARCELS: Record<string, Parcel> = {
  KP100001: { id: "KP100001", sender: "Kauri Kitchenware", recipientSuburb: "Ponsonby", service: "overnight", weightGrams: 1200 },
  KP100002: { id: "KP100002", sender: "Tui Books", service: "standard", weightGrams: 450 },
};

export function getParcel(id: string): Parcel | undefined {
  return PARCELS[id];
}

export function formatSuburb(parcel: Parcel): string {
  // Some parcels (rural delivery) have no suburb recorded yet.
  return parcel.recipientSuburb.toUpperCase();
}

export function deliveryLabel(id: string): string {
  const parcel = getParcel(id);
  if (!parcel) return "Unknown parcel";
  return `${parcel.id} to ${formatSuburb(parcel)}`;
}
