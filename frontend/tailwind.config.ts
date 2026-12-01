import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        race: { red: "#ef233c", ember: "#ff4d5f", ink: "#09090b", panel: "#141419" },
      },
      fontFamily: {
        display: ["Arial Narrow", "Arial", "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;
