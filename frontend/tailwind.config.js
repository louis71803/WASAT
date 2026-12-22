/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      aspectRatio: {
        cubic: "68 / 46",
      },
      colors: {
        wasat: {
          canvas: "var(--wasat-canvas)",
          surface: "var(--wasat-surface)",
          muted: "var(--wasat-surface-muted)",
          border: "var(--wasat-border)",
          text: "var(--wasat-text)",
          "text-muted": "var(--wasat-text-muted)",
          accent: "var(--wasat-accent)",
          "accent-hover": "var(--wasat-accent-hover)",
          "accent-soft": "var(--wasat-accent-soft)",
          sage: "var(--wasat-sage)",
        },
      },
    },
  },
  plugins: [],
};
