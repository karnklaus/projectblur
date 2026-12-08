// Typed client for the ProjectBlur backend. Paths are relative so the Vite dev
// proxy (vite.config.ts) and the packaged app that serves the build from the
// same origin both work without changes.

import type {
  DetectResponse,
  ExecutionProvider,
  ExecutionProviderInfo,
  Identity,
  StreamStatus,
  VideoResult,
  WhitelistList,
} from './types'

export interface DetectResult {
  data: DetectResponse
  /** Total server time in milliseconds (X-Server-Milliseconds header). */
  serverMs: number
  /** Detector-only time in milliseconds (X-Detection-Milliseconds header). */
  detectMs: number
}

/** Send one reduced JPEG frame and get face coordinates back. */
export async function detectFrame(
  jpeg: Blob,
  whitelistEnabled: boolean,
  minConfidence = 0,
): Promise<DetectResult> {
  const body = new FormData()
  body.append('image', jpeg, 'frame.jpg')
  body.append('whitelist_enabled', String(whitelistEnabled))
  body.append('min_confidence', String(minConfidence))

  const res = await fetch('/api/detect', { method: 'POST', body })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`detect failed: ${res.status} ${detail}`)
  }
  const data = (await res.json()) as DetectResponse
  return {
    data,
    serverMs: Number(res.headers.get('X-Server-Milliseconds') ?? 0),
    detectMs: Number(res.headers.get('X-Detection-Milliseconds') ?? 0),
  }
}

/** Liveness probe for the backend. */
export async function health(): Promise<boolean> {
  try {
    const res = await fetch('/health', { cache: 'no-store' })
    return res.ok
  } catch {
    return false
  }
}

/** Extract a human error from a FastAPI HTTPException ({detail}) or plain response. */
async function errorText(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string }
    if (data.detail) return data.detail
  } catch {
    /* not JSON */
  }
  return `${res.status} ${res.statusText}`
}

// ---- Video file ----

/** The sticker is drawn only in the live view; server paths anonymize 'emoji' as 'pixelate'. */
function serverMethod(method: string): string {
  return method === 'emoji' ? 'pixelate' : method
}

export interface VideoParams {
  inputFormat: string
  outputFormat: string
  method: string
  blurStrength: number
  pixelBlocks: number
  fillColor: string
  paddingRatio: number
  whitelistEnabled: boolean
}

export async function blurVideo(file: File, p: VideoParams): Promise<VideoResult> {
  const body = new FormData()
  body.append('video', file, file.name)
  body.append('input_format', p.inputFormat)
  body.append('output_format', p.outputFormat)
  body.append('method', serverMethod(p.method))
  body.append('blur_strength', String(p.blurStrength))
  body.append('pixel_blocks', String(p.pixelBlocks))
  body.append('fill_color', p.fillColor)
  body.append('padding_ratio', String(p.paddingRatio))
  body.append('whitelist_enabled', String(p.whitelistEnabled))

  const res = await fetch('/api/blur-video', { method: 'POST', body })
  if (!res.ok) throw new Error(await errorText(res))
  const blob = await res.blob()
  const disp = res.headers.get('Content-Disposition') ?? ''
  const match = /filename="?([^"]+)"?/.exec(disp)
  return {
    blob,
    filename: match?.[1] ?? `projectblur-anonymized.${p.outputFormat}`,
    frames: Number(res.headers.get('X-Frames-Processed') ?? 0),
    facesDetected: Number(res.headers.get('X-Faces-Detected') ?? 0),
  }
}

// ---- Stream / virtual camera ----

export interface StreamParams {
  source: string
  monitor: number
  device: number
  width: number
  height: number
  fps: number
  method: string
  blurStrength: number
  pixelBlocks: number
  fillColor: string
  paddingRatio: number
  detectionMaxEdge: number
  whitelistEnabled: boolean
}

export async function getStreamStatus(): Promise<StreamStatus> {
  const res = await fetch('/api/stream', { cache: 'no-store' })
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as StreamStatus
}

export async function startStream(p: StreamParams): Promise<StreamStatus> {
  const body = new FormData()
  body.append('source', p.source)
  body.append('monitor', String(p.monitor))
  body.append('device', String(p.device))
  body.append('width', String(p.width))
  body.append('height', String(p.height))
  body.append('fps', String(p.fps))
  body.append('method', serverMethod(p.method))
  body.append('blur_strength', String(p.blurStrength))
  body.append('pixel_blocks', String(p.pixelBlocks))
  body.append('fill_color', p.fillColor)
  body.append('padding_ratio', String(p.paddingRatio))
  body.append('detection_max_edge', String(p.detectionMaxEdge))
  body.append('whitelist_enabled', String(p.whitelistEnabled))

  const res = await fetch('/api/stream', { method: 'POST', body })
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as StreamStatus
}

export async function stopStream(): Promise<StreamStatus> {
  const res = await fetch('/api/stream', { method: 'DELETE' })
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as StreamStatus
}

// ---- Whitelist ----

export async function listWhitelist(): Promise<WhitelistList> {
  const res = await fetch('/api/whitelist', { cache: 'no-store' })
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as WhitelistList
}

export async function enrollFace(
  file: File,
  fields: { label: string; note: string; consentRecordedAt: string },
): Promise<Identity> {
  const body = new FormData()
  body.append('image', file, file.name)
  body.append('label', fields.label)
  body.append('note', fields.note)
  body.append('consent_recorded_at', fields.consentRecordedAt)

  const res = await fetch('/api/whitelist', { method: 'POST', body })
  if (!res.ok) throw new Error(await errorText(res))
  return ((await res.json()) as { identity: Identity }).identity
}

export async function updateWhitelist(
  label: string,
  fields: { note?: string; enabled?: boolean; consentRecordedAt?: string },
): Promise<Identity> {
  const body = new FormData()
  if (fields.note !== undefined) body.append('note', fields.note)
  if (fields.enabled !== undefined) body.append('enabled', String(fields.enabled))
  if (fields.consentRecordedAt !== undefined) {
    body.append('consent_recorded_at', fields.consentRecordedAt)
  }
  const res = await fetch(`/api/whitelist/${encodeURIComponent(label)}`, {
    method: 'PATCH',
    body,
  })
  if (!res.ok) throw new Error(await errorText(res))
  return ((await res.json()) as { identity: Identity }).identity
}

export async function removeWhitelist(label: string): Promise<number> {
  const res = await fetch(`/api/whitelist/${encodeURIComponent(label)}`, {
    method: 'DELETE',
  })
  if (!res.ok) throw new Error(await errorText(res))
  return ((await res.json()) as { removed_references: number }).removed_references
}

// ---- Inference / execution providers (DEC-010) ----

export async function getExecutionProviders(
  preference?: ExecutionProvider,
): Promise<ExecutionProviderInfo> {
  const query = preference ? `?preference=${encodeURIComponent(preference)}` : ''
  const res = await fetch(`/api/execution-providers${query}`, { cache: 'no-store' })
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as ExecutionProviderInfo
}
