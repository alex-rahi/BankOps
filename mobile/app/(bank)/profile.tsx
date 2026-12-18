import { useRouter } from "expo-router";
import { useEffect, useState } from "react";
import { Pressable, ScrollView, Text } from "react-native";

import { ApiError } from "../../src/api";
import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";
import { Banner, Button, Field, Message, Screen, Title } from "../../src/ui";

type Profile = { full_name: string; email: string; phone: string; address_line: string; city: string; region: string };
type Device = { id: string; name: string; platform: string; current: boolean };

export default function ProfileScreen() {
  const { call, signOut, user } = useSession();
  const { palette, toggle } = useTheme();
  const router = useRouter();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [devices, setDevices] = useState<Device[]>([]);
  const [phone, setPhone] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (user?.role !== "customer") return;
    call<Profile>("/v1/profile").then((body) => {
      setProfile(body);
      setPhone(body.phone);
    }).catch((err) => setError(err instanceof ApiError ? err.message : "Profile unavailable"));
    call<{ items: Device[] }>("/v1/auth/devices").then((body) => setDevices(body.items)).catch(() => undefined);
  }, [call, user]);

  async function save() {
    setError("");
    try {
      const body = await call<Profile>("/v1/profile", { method: "PATCH", body: { phone } });
      setProfile(body);
      setNotice("Profile updated.");
    } catch (err) {
      setNotice("");
      setError(err instanceof ApiError ? err.message : "Update failed");
    }
  }

  async function logout() {
    await signOut();
    router.replace("/login");
  }

  return (
    <Screen>
      <ScrollView>
        <Banner />
        <Title>Profile</Title>
        <Pressable accessibilityRole="button" accessibilityLabel="Toggle color mode" onPress={toggle}>
          <Text style={{ color: palette.copper, marginBottom: 12 }}>Switch to {palette.mode === "dark" ? "light" : "dark"} mode</Text>
        </Pressable>
        {profile ? <Text style={{ color: palette.ink, marginBottom: 8 }}>{profile.full_name} · {profile.email}</Text> : null}
        {profile ? <Text style={{ color: palette.muted, marginBottom: 12 }}>{profile.address_line}, {profile.city} {profile.region}</Text> : null}
        {user?.role === "customer" ? <Field label="Phone" value={phone} onChangeText={setPhone} placeholder="+1-555-0100" /> : <Message text="Staff profiles do not hold customer balances." />}
        {error ? <Message text={error} tone="bad" /> : null}
        {notice ? <Message text={notice} tone="good" /> : null}
        {user?.role === "customer" ? <Button label="Save phone" onPress={save} /> : null}
        <Text style={{ color: palette.ink, marginTop: 18, marginBottom: 8 }}>Registered devices</Text>
        {devices.map((device) => (
          <Text key={device.id} style={{ color: palette.muted, marginBottom: 6 }}>
            {device.name} · {device.platform}{device.current ? " · this device" : ""}
          </Text>
        ))}
        <Button label="Sign out" onPress={logout} />
      </ScrollView>
    </Screen>
  );
}
