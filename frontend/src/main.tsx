import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App'
// Fonts are bundled, so the app fetches nothing from outside.
import '@fontsource-variable/dm-sans'
import '@fontsource-variable/geist'
import '@fontsource-variable/geist-mono'
import '@fontsource-variable/hanken-grotesk'
import '@fontsource-variable/jetbrains-mono'
import '@fontsource-variable/newsreader'
import '@fontsource-variable/source-code-pro'
import '@fontsource/archivo/latin-900.css'
import './styles.css'

const container = document.getElementById('root')
if (!container) throw new Error('Root element #root is missing.')

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
