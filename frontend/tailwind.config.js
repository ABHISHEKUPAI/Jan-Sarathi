/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        civic: {
          navy: "#0F172A",
          blue: "#1E3A8A",
          light: "#F8FAFC",
          card: "#FFFFFF",
          border: "#E2E8F0",
          accent: "#D97706",
          emerald: "#059669",
        },
      },
    },
  },
  plugins: [],
};
