import React from "react";

export interface ButtonProps {
  kind?: "primary" | "secondary";
  onClick?: () => void;
  children: React.ReactNode;
}

// Shared Button
export function Button({ kind = "primary", onClick, children }: ButtonProps) {
  return (
    <button className={"btn btn-" + kind} onClick={onClick}>
      {children}
    </button>
  );
}
