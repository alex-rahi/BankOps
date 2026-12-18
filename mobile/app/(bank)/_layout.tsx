import { Tabs } from "expo-router";
import { useRouter } from "expo-router";
import { useEffect } from "react";

import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";

export default function BankLayout() {
  const { user, ready } = useSession();
  const { palette } = useTheme();
  const router = useRouter();
  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, user, router]);
  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: palette.background },
        headerTintColor: palette.ink,
        headerShadowVisible: false,
        tabBarStyle: { backgroundColor: palette.card, borderTopColor: palette.line },
        tabBarActiveTintColor: palette.copper,
        tabBarInactiveTintColor: palette.muted,
        tabBarIcon: () => null,
        tabBarIconStyle: { display: "none", width: 0, height: 0 },
      }}
    >
      <Tabs.Screen name="home" options={{ title: "Home" }} />
      <Tabs.Screen name="move" options={{ title: "Move" }} />
      <Tabs.Screen name="deposit" options={{ title: "Deposit" }} />
      <Tabs.Screen name="alerts" options={{ title: "Alerts" }} />
      <Tabs.Screen name="profile" options={{ title: "Profile" }} />
      <Tabs.Screen name="account/[id]" options={{ href: null, title: "Account" }} />
    </Tabs>
  );
}
