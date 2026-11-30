import React from "react";
import { Button } from "./Button";

export function RefundPanel({ onRefund }: { onRefund: () => void }) {
  return <Button kind="secondary" onClick={onRefund}>Refund</Button>;
}
