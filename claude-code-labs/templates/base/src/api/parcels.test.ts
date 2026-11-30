import { deliveryLabel } from "./parcels";

test("labels a known parcel", () => {
  expect(deliveryLabel("KP100001")).toBe("KP100001 to PONSONBY");
});
