/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      colors: {
        parchment: "#f8f4ec",
        ink: "#202124",
        cedar: "#315f55",
        wine: "#7d2948",
        gold: "#c79745",
      },
    },
  },
  plugins: [],
};

