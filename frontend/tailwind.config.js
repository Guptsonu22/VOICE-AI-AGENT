/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "sans-serif"],
        sans: ['"Plus Jakarta Sans"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      colors: {
        canvas: "#F4F3EE",
        ink: "#121821",
        rail: "#0F1722",
        tealSignal: "#0D7A6F",
        amberSignal: "#D97706",
        crimsonSignal: "#DC2626",
      },
    },
  },
  plugins: [],
};
