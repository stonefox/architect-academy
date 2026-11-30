import React from "react";
import { Button } from "./Button";

export function PayNow({ onPay }: { onPay: () => void }) {
  return <Button kind="primary" onClick={onPay}>Pay now</Button>;
}
