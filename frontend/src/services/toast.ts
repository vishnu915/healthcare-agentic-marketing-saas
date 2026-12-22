export function toast(message: string, tone: 'success' | 'error' = 'success') {
  window.dispatchEvent(new CustomEvent('carepilot-toast', { detail: { message, tone } }))
}
