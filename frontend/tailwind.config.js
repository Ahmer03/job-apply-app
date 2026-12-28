/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      colors: {
        brand: {
          50: '#f0f5fa',
          100: '#dce8f4',
          200: '#bfd5ea',
          300: '#92b8dc',
          400: '#5f93c7',
          500: '#3f74ab',
          600: '#2f5b8e',
          700: '#274a73',
          800: '#233f60',
          900: '#213650',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 16px rgba(15, 23, 42, 0.04)',
      },
    },
  },
  plugins: [],
}
