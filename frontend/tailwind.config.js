/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          red: '#E53E3E',
          charcoal: '#1A202C',
        }
      }
    },
  },
  plugins: [],
}
