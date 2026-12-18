/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts,js}'],
  theme: {
    extend: {
      colors: {
        brand: { 50: '#fff1f8', 100: '#ffe0f0', 400: '#ff8fd0', 500: '#d9468f', 600: '#c81e7a', 700: '#a11862', 900: '#4a1040' },
        surface: { 950: '#0c0820', 900: '#18113a', 800: '#322660' },
        slate: { 700: '#4c3a8c', 800: '#322660', 900: '#18113a', 950: '#0c0820' },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['"Space Grotesk"', 'Inter', 'sans-serif'],
      },
      backgroundImage: {
        'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        glow: 'radial-gradient(circle at center, rgba(200, 30, 122, 0.18) 0%, transparent 70%)',
        cta: 'linear-gradient(100deg, #c81e7a, #6d3beb)',
        aurora: 'radial-gradient(900px 520px at 85% -5%, rgba(0,190,255,.22), transparent 70%), radial-gradient(800px 600px at 10% 105%, rgba(255,40,150,.20), transparent 70%)',
      },
      boxShadow: {
        'glow-sm': '0 0 15px -3px rgba(200, 30, 122, 0.35)',
        'glow-md': '0 0 25px -5px rgba(200, 30, 122, 0.55)',
        hero: '0 30px 80px rgba(56, 217, 255, 0.22)',
      },
    },
  },
  plugins: [],
}
