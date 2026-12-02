/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: {
          DEFAULT: '#FAF8F5',
          subtle: '#F3EFEA',
          card: '#FFFFFF',
          code: '#F6F8FB',
        },
        ink: {
          primary: '#17191E',
          secondary: '#4E5562',
          muted: '#7A8291',
        },
        stone: {
          border: '#E6E1D8',
          input: '#DCD6CB',
        },
        editorial: {
          blue: '#2563EB',
          blueDark: '#1D4ED8',
          blueTint: '#EBF3FF',
          lavenderTint: '#F2EEFF',
          lavenderInk: '#6D28D9',
          sageTint: '#E8F6F0',
          sageInk: '#047857',
          amberTint: '#FEF8E6',
          amberInk: '#B45309',
          peachTint: '#FFF1E6',
          peachInk: '#C2410C',
          roseTint: '#FCEEF2',
          roseInk: '#BE185D',
        },
      },
      fontFamily: {
        serif: ['Fraunces', 'Georgia', 'serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        editorial: '0 8px 28px -6px rgba(23, 25, 30, 0.05), 0 2px 6px -1px rgba(23, 25, 30, 0.03)',
        soft: '0 4px 16px -2px rgba(23, 25, 30, 0.04)',
      },
    },
  },
  plugins: [],
};
