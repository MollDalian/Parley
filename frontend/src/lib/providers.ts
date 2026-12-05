import { ApiError } from './api.ts'
import type { CloudVendor, ProviderInfo } from './types'

/** Header that carries the user's key; the backend never stores it. */
export const KEY_HEADER = 'X-Provider-Key'

export async function fetchCloudVendors(): Promise<CloudVendor[]> {
  const response = await fetch('/api/providers', { headers: { Accept: 'application/json' } })
  if (!response.ok) throw new ApiError(`The server returned status ${response.status}.`)
  return (await response.json()) as CloudVendor[]
}

/** The models a key gives access to; throws ApiError when the key does not work. */
export async function fetchCloudProvider(vendor: CloudVendor, key: string): Promise<ProviderInfo> {
  const response = await fetch(`/api/providers/${encodeURIComponent(vendor.name)}/models`, {
    headers: { Accept: 'application/json', [KEY_HEADER]: key },
  })
  if (!response.ok) {
    let detail = `The server returned status ${response.status}.`
    try {
      const payload = (await response.json()) as { detail?: unknown }
      if (typeof payload.detail === 'string') detail = payload.detail
    } catch {
      /* no JSON body */
    }
    throw new ApiError(detail)
  }
  const data = (await response.json()) as { models: string[]; default_model: string }
  return {
    name: vendor.name,
    label: vendor.label,
    reachable: true,
    models: data.models,
    default_model: data.default_model,
    detail: null,
  }
}

/** A provider whose key did not work: shown as offline, with the reason. */
export function offlineProvider(vendor: CloudVendor, detail: string): ProviderInfo {
  return {
    name: vendor.name,
    label: vendor.label,
    reachable: false,
    models: [],
    default_model: '',
    detail,
  }
}
