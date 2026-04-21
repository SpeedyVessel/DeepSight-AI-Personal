import React from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";

// @ts-expect-error - This is for importing CSS, which doesn't have types.
import "./styles.css";

const container = document.getElementById("root");

if (!container) {
  throw new Error("Root element #root not found");
}

createRoot(container).render(<App />);