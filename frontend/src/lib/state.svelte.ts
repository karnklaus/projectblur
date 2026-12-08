// App-wide reactive state (Svelte 5 runes). Exported $state objects are shared
// singletons: mutating their properties updates every component that reads them.

import type { ExecutionProvider, MaskShape, Method, TabId, ThemeName } from './types'

const THEME_KEY = 'projectblur-theme'

function initialTheme(): ThemeName {
  try {
    const saved = localStorage.getItem(THEME_KEY) as ThemeName | null
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    /* storage may be blocked */
  }
  return window.matchMedia?.('(prefers-color-scheme: light)').matches
    ? 'light'
    : 'dark'
}

export const ui = $state({
  theme: initialTheme(),
  activeTab: 'live' as TabId,
})

export function applyTheme(): void {
  document.documentElement.setAttribute('data-theme', ui.theme)
}

export function toggleTheme(): void {
  ui.theme = ui.theme === 'light' ? 'dark' : 'light'
  try {
    localStorage.setItem(THEME_KEY, ui.theme)
  } catch {
    /* storage may be blocked */
  }
  applyTheme()
}

const SETTINGS_KEY = 'projectblur-settings'

/** Stickers offered by the live-view 'emoji' method. */
export const EMOJIS = ['🙂', '😎', '😷', '🐱', '🐶', '⭐', '🔒'] as const

const DEFAULT_SETTINGS = {
  method: 'gaussian' as Method,
  blurStrength: 45, // 3..99, higher = stronger
  pixelBlocks: 8, // 1..20, higher = coarser
  fillColor: '#000000',
  emoji: '🙂' as string, // one of EMOJIS; live view only
  paddingRatio: 0.15, // 0..0.5, expands each face box
  maskShape: 'rect' as MaskShape, // live view only
  minConfidence: 0, // 0..0.95; 0 = detector default, higher drops weak detections
  smoothing: 0.5, // 0..0.8 live-view box smoothing; boxes grow instantly, shrink smoothly
  lingerMs: 500, // 0..2000 keep blurring a face this long after detection loses it
  failSafe: true, // live view: hide the whole frame while detection is unavailable
  resolution: 640, // detector input max edge: 480 | 640 | 960
  whitelistEnabled: false,
  executionProvider: 'auto' as ExecutionProvider, // wired to backend in Phase 4
}

export type Settings = typeof DEFAULT_SETTINGS

/** Allowed values for enum-like settings; a saved value outside the list is ignored. */
const ALLOWED: Partial<Record<keyof Settings, readonly unknown[]>> = {
  method: ['gaussian', 'pixelate', 'solid', 'emoji'],
  maskShape: ['rect', 'rounded', 'ellipse'],
  resolution: [480, 640, 960],
  executionProvider: ['auto', 'cpu', 'gpu'],
  emoji: EMOJIS,
}

function isValidSetting(key: keyof Settings, value: unknown): boolean {
  const allowed = ALLOWED[key]
  if (allowed) return allowed.includes(value)
  const fallback = DEFAULT_SETTINGS[key]
  if (typeof fallback === 'number') return typeof value === 'number' && Number.isFinite(value)
  return typeof value === typeof fallback
}

/** Defaults overlaid with any valid values saved by a previous session. */
function loadSettings(): Settings {
  const merged: Settings = { ...DEFAULT_SETTINGS }
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? 'null')
    if (saved && typeof saved === 'object') {
      const record = saved as Record<string, unknown>
      for (const key of Object.keys(DEFAULT_SETTINGS) as (keyof Settings)[]) {
        if (isValidSetting(key, record[key])) {
          ;(merged as Record<string, unknown>)[key] = record[key]
        }
      }
    }
  } catch {
    /* storage may be blocked or hold corrupt JSON: use defaults */
  }
  return merged
}

/** Anonymization + detection settings shared across views. Persisted by `persistSettings`. */
export const settings = $state(loadSettings())

/** Save `settings` to localStorage whenever any field changes. Call once at startup. */
export function persistSettings(): void {
  $effect.root(() => {
    $effect(() => {
      const json = JSON.stringify(settings)
      try {
        localStorage.setItem(SETTINGS_KEY, json)
      } catch {
        /* storage may be blocked: settings still apply for this session */
      }
    })
  })
}

/** Restore every setting to its default (the saved copy follows via `persistSettings`). */
export function resetSettings(): void {
  Object.assign(settings, DEFAULT_SETTINGS)
}

/** Live readouts shown in the header. Updated (throttled) by the Live view. */
export const readouts = $state({
  status: 'No source',
  facesBlurred: '--' as string | number,
  source: 'None',
  fps: '--' as string | number,
})
