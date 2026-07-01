/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#4F46E5',
        understood: '#22C55E',
        partial: '#F59E0B',
        gap: '#EF4444',
      },
    },
  },
  plugins: [],
}
