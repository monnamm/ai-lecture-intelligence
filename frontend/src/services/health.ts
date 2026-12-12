export interface HealthResponse {
  status: string
  service: string
  version: string
}

export async function checkBackendHealth(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  const response = await fetch('/api/health', { signal })

  if (!response.ok) {
    throw new Error(`Health check failed: ${response.status}`)
  }

  const data: HealthResponse = await response.json()

  if (data.status !== 'ok') {
    throw new Error('Backend is not healthy')
  }

  return data
}
