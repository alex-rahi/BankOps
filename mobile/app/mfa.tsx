import { useRouter } from "expo-router";
import { useState } from "react";

import { ApiError } from "../src/api";
import { useSession } from "../src/session";
import { Banner, Button, Field, Message, Screen, Title } from "../src/ui";

export default function Mfa() {
  const router = useRouter();
  const { confirmMfa, mfaToken } = useSession();
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError("");
    try {
      await confirmMfa(code.trim());
      router.replace("/home");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Verification failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Banner />
      <Title>Verify it's you</Title>
      <Message text={mfaToken ? "Enter the 6-digit simulated code." : "The sign-in challenge is missing. Start again."} />
      <Field label="Verification code" value={code} onChangeText={setCode} keyboardType="number-pad" placeholder="000000" />
      {error ? <Message text={error} tone="bad" /> : null}
      <Button label={busy ? "Verifying" : "Verify"} onPress={submit} disabled={busy || code.length !== 6} />
    </Screen>
  );
}
