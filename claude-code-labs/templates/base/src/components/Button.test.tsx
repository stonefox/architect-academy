import { render, screen } from "@testing-library/react";
import { Button } from "./Button";

test("renders its label", () => {
  render(<Button>Send</Button>);
  expect(screen.getByText("Send")).toBeTruthy();
});
