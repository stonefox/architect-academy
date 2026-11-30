export type ServiceLevel = "standard" | "overnight" | "rural";

export interface Parcel {
  id: string;
  sender: string;
  recipientSuburb?: string;
  service: ServiceLevel;
  weightGrams: number;
}
