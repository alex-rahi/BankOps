import { useEffect, useState } from "react";
import { Pressable, Text } from "react-native";

import { ApiError, idempotencyKey } from "../../src/api";
import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";
import { dollarsToCents, validateDeposit } from "../../src/validation";
import { Banner, Button, Field, Message, Screen, Title, money } from "../../src/ui";

type Account = { id: string; nickname: string; mask: string };

export default function Deposit() {
  const { call } = useSession();
  const { palette } = useTheme();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [accountId, setAccountId] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    call<{ items: Account[] }>("/v1/accounts").then((body) => {
      setAccounts(body.items);
      setAccountId(body.items[0]?.id || "");
    }).catch((err) => setError(err instanceof ApiError ? err.message : "Accounts unavailable"));
  }, [call]);

  async function submit() {
    const cents = dollarsToCents(amount);
    const problem = validateDeposit({ accountId, amountCents: cents ?? -1 });
    if (problem || cents === null) {
      setError(problem || "Enter an amount like 40.00");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const body = await call<{ status: string }>("/v1/deposits", {
        method: "POST",
        idempotencyKey: idempotencyKey("deposit"),
        body: {
          account_id: accountId,
          amount_cents: cents,
          front_image_token: "simulated-front",
          back_image_token: "simulated-back",
        },
      });
      setNotice(
        body.status === "posted"
          ? `${money(cents)} was posted. The check image was hashed and not stored.`
          : `${money(cents)} is pending review because it is above $10,000.`,
      );
      setAmount("");
    } catch (err) {
      setNotice("");
      setError(err instanceof ApiError ? err.message : "Deposit failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Banner />
      <Title>Deposit a check</Title>
      <Text style={{ color: palette.muted, marginBottom: 12 }}>
        This captures a simulated image token. No camera photo is uploaded or retained.
      </Text>
      {accounts.map((account) => (
        <Pressable key={account.id} accessibilityRole="button" onPress={() => setAccountId(account.id)}>
          <Text style={{ color: accountId === account.id ? palette.copper : palette.ink, marginBottom: 8 }}>
            {account.nickname} ···· {account.mask}
          </Text>
        </Pressable>
      ))}
      <Field label="Amount" value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="40.00" />
      {error ? <Message text={error} tone="bad" /> : null}
      {notice ? <Message text={notice} tone="good" /> : null}
      <Button label={busy ? "Submitting" : "Submit deposit"} onPress={submit} disabled={busy} />
    </Screen>
  );
}
