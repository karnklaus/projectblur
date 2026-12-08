// Built-in anonymization presets for the Main (live) view. A preset sets every
// key in PRESET_KEYS; other settings (whitelist, fill colour, sticker, execution
// provider) are left as the user chose them. No preset turns the fail-safe off.

import { settings, type Settings } from './state.svelte'

const PRESET_KEYS = [
  'method',
  'blurStrength',
  'pixelBlocks',
  'paddingRatio',
  'maskShape',
  'resolution',
  'smoothing',
  'lingerMs',
  'minConfidence',
  'failSafe',
] as const

type PresetValues = Pick<Settings, (typeof PRESET_KEYS)[number]>

export interface Preset {
  id: string
  label: string
  values: PresetValues
}

export const PRESETS: readonly Preset[] = [
  {
    id: 'balanced',
    label: 'Balanced (default)',
    values: {
      method: 'gaussian',
      blurStrength: 45,
      pixelBlocks: 8,
      paddingRatio: 0.15,
      maskShape: 'rect',
      resolution: 640,
      smoothing: 0.5,
      lingerMs: 500,
      minConfidence: 0,
      failSafe: true,
    },
  },
  {
    id: 'max-privacy',
    label: 'Maximum privacy',
    values: {
      method: 'pixelate',
      blurStrength: 45,
      pixelBlocks: 16,
      paddingRatio: 0.3,
      maskShape: 'rect',
      resolution: 960,
      smoothing: 0.6,
      lingerMs: 1000,
      minConfidence: 0,
      failSafe: true,
    },
  },
  {
    id: 'fast',
    label: 'Fast · low CPU',
    values: {
      method: 'gaussian',
      blurStrength: 45,
      pixelBlocks: 8,
      paddingRatio: 0.2,
      maskShape: 'rect',
      resolution: 480,
      smoothing: 0.4,
      lingerMs: 500,
      minConfidence: 0,
      failSafe: true,
    },
  },
  {
    id: 'emoji',
    label: 'Friendly · emoji',
    values: {
      method: 'emoji',
      blurStrength: 45,
      pixelBlocks: 8,
      paddingRatio: 0.2,
      maskShape: 'ellipse',
      resolution: 640,
      smoothing: 0.5,
      lingerMs: 700,
      minConfidence: 0,
      failSafe: true,
    },
  },
]

/** Apply a preset's values to the shared settings. Unknown ids are ignored. */
export function applyPreset(id: string): void {
  const preset = PRESETS.find((p) => p.id === id)
  if (preset) Object.assign(settings, preset.values)
}

/** Id of the preset the current settings match exactly, or 'custom'. */
export function currentPresetId(): string {
  const match = PRESETS.find((p) =>
    PRESET_KEYS.every((key) => {
      const want = p.values[key]
      const have = settings[key]
      return typeof want === 'number' && typeof have === 'number'
        ? Math.abs(want - have) < 1e-6
        : want === have
    }),
  )
  return match?.id ?? 'custom'
}
