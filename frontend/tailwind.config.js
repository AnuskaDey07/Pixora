/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts,js}'],
  theme: {
    extend: {
      colors: {
        // Graphite neutrals with one iris accent.
        brand: { 50: '#f1f2ff', 100: '#e3e5ff', 400: '#9aa0ff', 500: '#7b82f5', 600: '#6168e8', 700: '#4b50c4', 900: '#23265e' },
        surface: { 950: '#0b0c10', 900: '#13151b', 800: '#1d2029' },
        slate: { 100: '#eceef3', 200: '#d4d8e1', 300: '#b4b9c6', 400: '#8f95a5', 500: '#6d7385', 600: '#4e5364', 700: '#343846', 800: '#1d2029', 900: '#13151b', 950: '#0b0c10' },
      },
      fontFamily: {
        sans: ['Manrope', 'system-ui', 'sans-serif'],
        display: ['"Bricolage Grotesque"', 'Manrope', 'sans-serif'],
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        glow: 'radial-gradient(circle at center, rgba(123, 130, 245, 0.14) 0%, transparent 70%)',
        cta: 'linear-gradient(180deg, #8a90ff, #6168e8)',
        aurora: 'radial-gradient(1100px 520px at 12% -10%, rgba(123,130,245,.13), transparent 70%)',
      },
      borderRadius: { '4xl': '2rem' },
      boxShadow: {
        'glow-sm': '0 1px 2px rgba(0,0,0,.4)',
        'glow-md': '0 8px 24px -8px rgba(97,104,232,.45)',
        hero: '0 30px 80px -20px rgba(0,0,0,.6)',
        card: '0 1px 0 rgba(255,255,255,.04) inset, 0 12px 32px -16px rgba(0,0,0,.7)',
      },
    },
  },
  plugins: [],
}
