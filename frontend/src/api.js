// Empty means "the same address as the page". Vite (npm run dev) and Nginx (Docker)
// both pass /api requests on to the back end.
const API_BASE = import.meta.env.VITE_API_URL || ''

// FastAPI sends `detail` as a string, or as a list of field errors for invalid input
async function errorFromResponse(res, fallback) {
  let detail
  try {
    detail = (await res.json())?.detail
  } catch {
    // ignore non-JSON error body
  }
  if (Array.isArray(detail)) {
    detail = detail
      .map((item) => {
        const field = (item?.loc || []).filter((part) => part !== 'body').join('.')
        const message = item?.msg || 'Invalid value'
        return field ? `${field}: ${message}` : message
      })
      .join('; ')
  }
  return new Error(typeof detail === 'string' && detail ? detail : fallback)
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })
  if (!res.ok) {
    throw await errorFromResponse(res, `Request failed (${res.status})`)
  }
  return res.json()
}

export function getHealth() {
  return request('/api/health')
}

export function getProfile() {
  return request('/api/profile')
}

export function saveProfile(profile) {
  return request('/api/profile', {
    method: 'PUT',
    body: JSON.stringify(profile),
  })
}

export function generateApplication(payload) {
  return request('/api/generate', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export async function uploadAndParseCv(file) {
  const formData = new FormData()
  formData.append('file', file)
  const res = await fetch(`${API_BASE}/api/parse-cv`, {
    method: 'POST',
    body: formData,
  })
  if (!res.ok) {
    throw await errorFromResponse(res, `CV upload failed (${res.status})`)
  }
  return res.json()
}

export async function downloadPreviewPdf(company, date, cv) {
  const res = await fetch(`${API_BASE}/api/preview-pdf`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ company, date, cv }),
  })
  if (!res.ok) {
    throw await errorFromResponse(res, 'Could not generate PDF preview.')
  }
  const blob = await res.blob()
  const disposition = res.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="([^"]+)"/)
  const filename = match ? match[1] : 'tailored-cv.pdf'

  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
  return filename
}

export function checkCvPages(cv) {
  return request('/api/check-pdf', {
    method: 'POST',
    body: JSON.stringify({ cv }),
  })
}

export function getApplications() {
  return request('/api/applications')
}

export function saveApplication(payload) {
  return request('/api/applications', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function sendApplicationEmail(payload) {
  return request('/api/send-email', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateApplicationStatus(id, status) {
  return request(`/api/applications/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function deleteApplication(id) {
  return request(`/api/applications/${id}`, {
    method: 'DELETE',
  })
}

export function getPdfUrl(pdfUrlOrFilename) {
  if (!pdfUrlOrFilename) return '#'
  if (pdfUrlOrFilename.startsWith('http')) return pdfUrlOrFilename
  if (pdfUrlOrFilename.startsWith('/api/')) return `${API_BASE}${pdfUrlOrFilename}`
  return `${API_BASE}/api/pdf/${encodeURIComponent(pdfUrlOrFilename)}`
}
