import { useRouter } from "expo-router";
import { useState } from "react";
import { Text } from "react-native";

import { ApiError } from "../src/api";
import { useSession } from "../src/session";
import { useTheme } from "../src/theme";
import { Banner, Button, Field, Message, Screen, Title } from "../src/ui";

const DEMOS = [
  ["Jordan Hale", "jordan.hale@example.test", "SecureBank#Demo1", "482913"],
  ["Priya Nair", "priya.nair@example.test", "SecureBank#Demo1", "193847"],
];

export default function Login() {
  const router = useRouter();
  const { signIn } = useSession();
  const { palette } = useTheme();
  const [email, setEmail] = useState("jordan.hale@example.test");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      await signIn(email.trim(), password);
      router.push("/mfa");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Banner />
      <Title>Welcome back</Title>
      <Field label="Email" value={email} onChangeText={setEmail} keyboardType="email-address" />
      <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry />
      {error ? <Message text={error} tone="bad" /> : null}
      <Button label={busy ? "Checking" : "Continue"} onPress={submit} disabled={busy} />
      <Text style={{ color: palette.muted, marginTop: 22 }}>Synthetic profiles for this demo</Text>
      {DEMOS.map(([name, demoEmail, demoPassword, code]) => (
        <Text key={demoEmail} style={{ color: palette.ink, marginTop: 8 }}>
          {name}: {demoEmail} / {demoPassword} / code {code}
        </Text>
      ))}
    </Screen>
  );
}
