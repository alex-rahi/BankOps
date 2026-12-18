import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { useColorScheme } from "react-native";

import { readSecret, writeSecret } from "./storage";

export type Palette = {
  background: string;
  card: string;
  ink: string;
  muted: string;
  line: string;
  copper: string;
  good: string;
  bad: string;
  mode: "light" | "dark";
};

const light: Palette = {
  background: "#f3ecdf",
  card: "#fffaf3",
  ink: "#1e1a16",
  muted: "#6e645b",
  line: "#e4d8c8",
  copper: "#b85c38",
  good: "#1f7a4d",
  bad: "#9d3b32",
  mode: "light",
};

const dark: Palette = {
  background: "#12151c",
  card: "#1c2230",
  ink: "#f4efe6",
  muted: "#b7b1a6",
  line: "#2c3548",
  copper: "#e0a07a",
  good: "#8fce7a",
  bad: "#e08b7a",
  mode: "dark",
};

const ThemeContext = createContext({ palette: light, toggle: () => undefined as void });

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [mode, setMode] = useState<"light" | "dark" | null>(null);
  useEffect(() => {
    readSecret("securebank.theme").then((value) => {
      if (value === "light" || value === "dark") setMode(value);
    });
  }, []);
  const resolved = mode || (system === "dark" ? "dark" : "light");
  const value = useMemo(
    () => ({
      palette: resolved === "dark" ? dark : light,
      toggle: () => {
        const next = resolved === "dark" ? "light" : "dark";
        setMode(next);
        writeSecret("securebank.theme", next);
      },
    }),
    [resolved],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}
