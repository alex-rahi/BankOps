import { Stack } from "expo-router/stack";
import { StatusBar } from "expo-status-bar";

import { SessionProvider } from "../src/session";
import { ThemeProvider, useTheme } from "../src/theme";

function RoutedStack() {
  const { palette } = useTheme();
  return (
    <>
      <StatusBar style={palette.mode === "dark" ? "light" : "dark"} />
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: palette.background } }}>
        <Stack.Screen name="index" />
        <Stack.Screen name="login" />
        <Stack.Screen name="mfa" />
        <Stack.Screen name="(bank)" />
      </Stack>
    </>
  );
}

export default function RootLayout() {
  return (
    <ThemeProvider>
      <SessionProvider>
        <RoutedStack />
      </SessionProvider>
    </ThemeProvider>
  );
}
