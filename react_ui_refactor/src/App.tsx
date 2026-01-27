import React from "react";

export default function App() {
  const mode = __MODE__
  return (
    <main className="app">
      <h1>React + TypeScript + Webpack</h1>
      <p>Hot reload is enabled via webpack-dev-server.</p>
      <p>Current mode: {mode}</p>
    </main>
  );
}
