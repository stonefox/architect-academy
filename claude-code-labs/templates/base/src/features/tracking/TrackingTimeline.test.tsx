import { render, screen } from "@testing-library/react";
import { TrackingTimeline } from "./TrackingTimeline";

test("lists scan events", () => {
  render(<TrackingTimeline events={["Picked up"]} onRefresh={() => {}} />);
  expect(screen.getByText("Picked up")).toBeTruthy();
});
