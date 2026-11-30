import { render, screen } from "@testing-library/react";
import { ParcelCard } from "./ParcelCard";

test("shows the parcel id", () => {
  render(<ParcelCard parcel={{ id: "KP100001", sender: "x", service: "standard", weightGrams: 1 }} onTrack={() => {}} />);
  expect(screen.getByText("KP100001")).toBeTruthy();
});
