import { useRouter } from "expo-router";
import { useCallback, useState } from "react";
import { ScrollView, Text } from "react-native";
import { useFocusEffect } from "expo-router";

import { ApiError } from "../../src/api";
import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";
import { Banner, Card, Loading, Message, Screen, Title, money } from "../../src/ui";

type Account = { id: string; nickname: string; mask: string; account_type: string; balance_cents: number };
type Transaction = { id: string; description: string; amount_cents: number; direction: string; posted_at: string };
type Overview = { customer_name: string; total_balance_cents: number; accounts: Account[]; recent_transactions: Transaction[] };

export default function Home() {
  const { call, user } = useSession();
  const { palette } = useTheme();
  const router = useRouter();
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    if (!user) return;
    call<Overview>("/v1/overview")
      .then((body) => {
        setData(body);
        setError("");
      })
      .catch((err) => setError(err instanceof ApiError ? err.message : "Could not load accounts"));
  }, [call, user]);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  return (
    <Screen>
      <ScrollView>
        <Banner />
        <Title>{data ? `Hello, ${data.customer_name.split(" ")[0]}` : "Home"}</Title>
        {error ? <Message text={error} tone="bad" /> : null}
        {!data && !error ? <Loading /> : null}
        {data ? (
          <Card>
            <Text style={{ color: palette.muted }}>Total across your accounts</Text>
            <Text style={{ color: palette.ink, fontFamily: "Georgia", fontSize: 36 }}>{money(data.total_balance_cents)}</Text>
          </Card>
        ) : null}
        {data?.accounts.map((account) => (
          <Card key={account.id} onPress={() => router.push(`/account/${account.id}`)}>
            <Text style={{ color: palette.muted }}>{account.account_type} ···· {account.mask}</Text>
            <Text style={{ color: palette.ink, fontSize: 20, marginTop: 4 }}>{account.nickname}</Text>
            <Text style={{ color: palette.ink, fontFamily: "Georgia", fontSize: 28 }}>{money(account.balance_cents)}</Text>
          </Card>
        ))}
        <Text style={{ color: palette.ink, fontSize: 18, marginVertical: 8 }}>Recent activity</Text>
        {data?.recent_transactions.slice(0, 6).map((item) => (
          <Text key={item.id} style={{ color: palette.ink, marginBottom: 8 }}>
            {item.description} · {item.direction === "debit" ? "−" : "+"}{money(item.amount_cents)}
          </Text>
        ))}
      </ScrollView>
    </Screen>
  );
}
