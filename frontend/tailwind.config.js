/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        sea: {
          deep: "#124E4A",
          teal: "#176B63",
          DEFAULT: "#2E8B7F",
          mint: "#78BFA9",
          soft: "#C5E5D8",
          pale: "#E6F4EF",
        },
        cream: "#F7F8F2",
        forest: "#193B36",
        muted: "#718681",
        gold: "#C9A24A",
        clay: "#8F4D45",
      },
      fontFamily: {
        sans: ["Manrope", "Segoe UI", "sans-serif"],
      },
      boxShadow: {
        soft: "0 18px 40px -28px rgba(18, 78, 74, 0.55)",
      },
      backgroundImage: {
        brand: "linear-gradient(135deg, #124E4A 0%, #176B63 55%, #2E8B7F 100%)",
        mint: "linear-gradient(135deg, #78BFA9 0%, #C5E5D8 100%)",
      },
    },
  },
  plugins: [],
};
