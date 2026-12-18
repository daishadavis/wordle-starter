export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

async function request(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_URL}${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new ApiError('Could not reach the server. Is the backend running?', 0)
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    if (typeof data?.detail === 'string') message = data.detail
    else if (Array.isArray(data?.detail) && data.detail[0]?.msg) message = data.detail[0].msg
    throw new ApiError(message, response.status)
  }
  return data
}

export const api = {
  listGames: () => request('/games'),
  getGame: (id) => request(`/games/${id}`),
  createGame: (wordLength) =>
    request('/games', { method: 'POST', body: JSON.stringify({ word_length: wordLength }) }),
  deleteGame: (id) => request(`/games/${id}`, { method: 'DELETE' }),
  submitGuess: (id, guess) =>
    request(`/games/${id}/guesses`, { method: 'POST', body: JSON.stringify({ guess }) }),
}
