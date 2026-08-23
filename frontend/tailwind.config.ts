import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: {
          950: "#0a0e12",
          900: "#0e1319",
          850: "#121922",
          800: "#17202b",
          700: "#1f2b39",
          600: "#2c3d51",
        },
        accent: {
          DEFAULT: "#4cc3e8",
          dim: "#2a7f9e",
          faint: "#173846",
        },
        paper: "#e8e4dc",
        mute: "#8296a8",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "Consolas", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
