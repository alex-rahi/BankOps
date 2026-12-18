import { useEffect, useState } from "react";
import { Pressable, Text } from "react-native";

import { ApiError, idempotencyKey } from "../../src/api";
import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";
import { dollarsToCents, validateTransfer } from "../../src/validation";
import { Banner, Button, Field, Message, Screen, Title, money } from "../../src/ui";

type Account = { id: string; nickname: string; mask: string; balance_cents: number };

export default function Move() {
  const { call } = useSession();
  const { palette } = useTheme();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [amount, setAmount] = useState("");
  const [memo, setMemo] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  function loadAccounts(selectDefaults: boolean) {
    call<{ items: Account[] }>("/v1/accounts").then((body) => {
      setAccounts(body.items);
      if (selectDefaults) {
        setFromId(body.items[0]?.id || "");
        setToId(body.items[1]?.id || "");
      }
    }).catch((err) => setError(err instanceof ApiError ? err.message : "Accounts unavailable"));
  }

  useEffect(() => {
    loadAccounts(true);
  }, [call]);

  async function submit() {
    const cents = dollarsToCents(amount);
    const problem = validateTransfer({
      fromAccountId: fromId,
      toAccountId: toId,
      amountCents: cents ?? -1,
      maxCents: 250000,
    });
    if (problem || cents === null) {
      setError(problem || "Enter an amount like 25.00");
      setNotice("");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const body = await call<{ status: string }>("/v1/transfers", {
        method: "POST",
        idempotencyKey: idempotencyKey("transfer"),
        body: { from_account_id: fromId, to_account_id: toId, amount_cents: cents, memo },
      });
      setNotice(body.status === "completed" ? `Moved ${money(cents)}.` : `Transfer ${body.status}.`);
      setAmount("");
      loadAccounts(false);
    } catch (err) {
      setNotice("");
      setError(err instanceof ApiError ? err.message : "Transfer failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Banner />
      <Title>Move money</Title>
      <Text style={{ color: palette.muted, marginBottom: 12 }}>Between your own simulated accounts. Limit $2,500 per transfer.</Text>
      {accounts.map((account) => (
        <Pressable key={account.id} accessibilityRole="button" accessibilityLabel={`From ${account.nickname}`} onPress={() => setFromId(account.id)}>
          <Text style={{ color: fromId === account.id ? palette.copper : palette.ink, marginBottom: 6 }}>
            From {account.nickname} ···· {account.mask} ({money(account.balance_cents)})
          </Text>
        </Pressable>
      ))}
      {accounts.map((account) => (
        <Pressable key={`to-${account.id}`} accessibilityRole="button" accessibilityLabel={`To ${account.nickname}`} onPress={() => setToId(account.id)}>
          <Text style={{ color: toId === account.id ? palette.copper : palette.ink, marginBottom: 6 }}>
            To {account.nickname}
          </Text>
        </Pressable>
      ))}
      <Field label="Amount" value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="25.00" />
      <Field label="Memo" value={memo} onChangeText={setMemo} placeholder="Optional" />
      {error ? <Message text={error} tone="bad" /> : null}
      {notice ? <Message text={notice} tone="good" /> : null}
      <Button label={busy ? "Moving" : "Transfer"} onPress={submit} disabled={busy} />
    </Screen>
  );
}
