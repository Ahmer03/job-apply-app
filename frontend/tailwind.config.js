const token = (name) => `rgb(var(--${name}) / <alpha-value>)`

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Schibsted Grotesk"', 'Segoe UI', 'system-ui', 'sans-serif'],
        paper: ['Helvetica', 'Arial', 'sans-serif'], // matches the generated PDF
      },
      // Values live in src/index.css, once per theme
      colors: {
        canvas: token('canvas'),
        surface: token('surface'),
        ink: token('ink'),
        muted: token('muted'),
        line: token('line'),
        accent: { DEFAULT: token('accent'), ink: token('accent-ink') },
        warn: token('warn'),
        danger: token('danger'),
      },
    },
  },
  plugins: [],
}
