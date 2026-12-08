import { mount } from 'svelte'
import './app.css'
import App from './App.svelte'
import { applyTheme, persistSettings } from './lib/state.svelte'

// Apply the resolved theme before first paint to avoid a flash of the wrong palette.
applyTheme()
persistSettings()

const app = mount(App, {
  target: document.getElementById('app')!,
})

export default app
