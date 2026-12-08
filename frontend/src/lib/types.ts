// Shared types mirroring the FastAPI contract in src/projectblur/web/app.py.

/** Face box in the reduced-frame coordinate space returned by /api/detect. */
export interface Box {
  x1: number
  y1: number
  x2: number
  y2: number
  /** True only when whitelist is enabled and this face matched an enrolled person. */
  authorized: boolean
}

/** JSON body of POST /api/detect. */
export interface DetectResponse {
  /** Width of the reduced frame the coordinates are expressed in. */
  width: number
  /** Height of the reduced frame the coordinates are expressed in. */
  height: number
  faces_detected: number
  faces_authorized: number
  whitelist_status: 'off' | 'on' | 'unavailable'
  boxes: Box[]
}

/** 'emoji' is live-view only: server paths (video, stream) render it as 'pixelate'. */
export type Method = 'gaussian' | 'pixelate' | 'solid' | 'emoji'
export type MaskShape = 'rect' | 'rounded' | 'ellipse'
export type TabId = 'live' | 'video' | 'stream' | 'whitelist' | 'settings'
export type ThemeName = 'dark' | 'light'
export type ExecutionProvider = 'auto' | 'cpu' | 'gpu'

/** GET/POST/DELETE /api/stream — mirrors StreamStatus.as_dict(). */
export interface StreamStatus {
  running: boolean
  device: string
  source: string
  width: number
  height: number
  fps: number
  whitelist_enabled: boolean
  error: string | null
  statistics: Record<string, number | string>
}

/** One enrolled person from /api/whitelist (never embeddings or images). */
export interface Identity {
  label: string
  reference_count: number
  enrolled_at: string
  note: string
  consent_recorded_at: string
  enabled: boolean
}

export interface WhitelistList {
  identities: Identity[]
  threshold: number
}

/** Result of POST /api/blur-video. */
export interface VideoResult {
  blob: Blob
  filename: string
  frames: number
  facesDetected: number
}

/** GET /api/execution-providers — mirrors inference.describe(). */
export interface ExecutionProviderInfo {
  preference: ExecutionProvider
  available: string[]
  resolved: string[]
  active: string
  gpu_available: boolean
  onnxruntime_present: boolean
}
