import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      // Warm paper palette from the "Verify Side-by-side" design direction.
      colors: {
        ink: "#26231e",
        paper: "#f6f3ec",
        panel: "#fcfaf5",
        line: "#e9e3d5",
        line2: "#e2dccd",
        mute: "#8d8779",
        faint: "#a9a294",
        hl: "#f8cfae",
        leaf: "#7aa05c",
        tick: "#d8d1bf",
        sand: "#eee8da",
      },
      fontFamily: {
        sans: ["Helvetica Neue", "Helvetica", "Arial", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
