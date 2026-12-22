/** @type {import('tailwindcss').Config} */
export default { content: ['./index.html', './src/**/*.{ts,tsx}'], theme: { extend: { colors: { navy: '#0F172A', teal: '#0D9488', indigo: '#6366F1', violet: '#8B5CF6', canvas: '#F8FAFC' }, fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui'] }, boxShadow: { soft: '0 8px 32px rgba(15,23,42,.05)' } } }, plugins: [] }
