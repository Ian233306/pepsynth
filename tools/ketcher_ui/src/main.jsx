import React from 'react'
import { createRoot } from 'react-dom/client'
import { Editor } from 'ketcher-react'
import { StandaloneStructServiceProvider } from 'ketcher-standalone'
import 'ketcher-react/dist/index.css'
import './app.css'

const structServiceProvider = new StandaloneStructServiceProvider()

const rootEl = document.getElementById('ketcher-root')
const errorEl = document.getElementById('ketcher-error')

function showError(message) {
  window.__pepsynthKetcherError = String(message)
  if (errorEl) {
    errorEl.textContent = `Ketcher 初始化失败：${message}`
    errorEl.hidden = false
  }
  window.dispatchEvent(new CustomEvent('pepsynth:ketcher-error', { detail: String(message) }))
}

function App() {
  return (
    <Editor
      staticResourcesUrl=""
      structServiceProvider={structServiceProvider}
      errorHandler={showError}
      disableMacromoleculesEditor={true}
      onInit={(ketcher) => {
        window.ketcher = ketcher
        window.__pepsynthKetcherReady = true
        window.dispatchEvent(new CustomEvent('pepsynth:ketcher-ready'))
      }}
    />
  )
}

if (rootEl) {
  createRoot(rootEl).render(<App />)
}
