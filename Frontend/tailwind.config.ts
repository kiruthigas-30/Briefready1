import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          deep: "#160B2C",
          purple: "#6D28D9",
          violet: "#A78BFA",
          lime: "#B6F34A",
          bg: "#F8F7FC",
          dark: "#211336",
        },
        status: {
          confirmed: "#16A34A",
          unclear: "#EAB308",
          missing: "#EF4444",
        },
      },
      fontFamily: {
        heading: ["var(--font-space-grotesk)", "system-ui", "sans-serif"],
        body: ["var(--font-inter)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
