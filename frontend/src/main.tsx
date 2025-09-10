import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
// weights for fonts used in UI for buttons, headers, ect...
import '@fontsource/roboto/400.css'; // Regular body text, helper txt, most labels.
import '@fontsource/roboto/500.css'; // Buttons, tabs, small headings.
import '@fontsource/roboto/700.css'; // Section headers, counts, key words (used sparingly).


createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
