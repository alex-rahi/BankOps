import { useLocalSearchParams } from "expo-router";
import { useEffect, useState } from "react";
import { ScrollView, Text } from "react-native";

import { ApiError } from "../../../src/api";
import { useSession } from "../../../src/session";
import { useTheme } from "../../../src/theme";
import { Banner, Field, Loading, Message, Screen, Title, money } from "../../../src/ui";

type Account = { nickname: string; mask: string; balance_cents: number; account_type: string };
type Transaction = { id: string; description: string; amount_cents: number; direction: string; category: string };

export default function AccountDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { call } = useSession();
  const { palette } = useTheme();
  const [account, setAccount] = useState<Account | null>(null);
  const [items, setItems] = useState<Transaction[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!id) return;
    call<Account>(`/v1/accounts/${id}`)
      .then(setAccount)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Account unavailable"));
  }, [call, id]);

  useEffect(() => {
    if (!id) return;
    const handle = setTimeout(() => {
      const params = new URLSearchParams({ account_id: id });
      if (query.trim()) params.set("q", query.trim());
      call<{ items: Transaction[] }>(`/v1/transactions?${params.toString()}`)
        .then((body) => setItems(body.items))
        .catch((err) => setError(err instanceof ApiError ? err.message : "Activity unavailable"));
    }, 250);
    return () => clearTimeout(handle);
  }, [call, id, query]);

  return (
    <Screen>
      <ScrollView>
        <Banner />
        {!account && !error ? <Loading /> : null}
        {account ? <Title>{account.nickname}</Title> : <Title>Account</Title>}
        {account ? <Text style={{ color: palette.muted, marginBottom: 12 }}>{account.account_type} ···· {account.mask} · {money(account.balance_cents)}</Text> : null}
        <Field label="Search activity" value={query} onChangeText={setQuery} placeholder="Merchant or description" />
        {error ? <Message text={error} tone="bad" /> : null}
        {items.map((item) => (
          <Text key={item.id} style={{ color: palette.ink, marginBottom: 10 }}>
            {item.description} · {item.category} · {item.direction === "debit" ? "−" : "+"}{money(item.amount_cents)}
          </Text>
        ))}
        {account && items.length === 0 ? <Message text="No activity matches that search." /> : null}
      </ScrollView>
    </Screen>
  );
}
