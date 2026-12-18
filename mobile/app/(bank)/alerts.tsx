import { useCallback, useState } from "react";
import { Pressable, ScrollView, Text } from "react-native";
import { useFocusEffect } from "expo-router";

import { ApiError } from "../../src/api";
import { useSession } from "../../src/session";
import { useTheme } from "../../src/theme";
import { Banner, Loading, Message, Screen, Title } from "../../src/ui";

type Note = { id: string; title: string; body: string; read: boolean; category: string };

export default function Alerts() {
  const { call } = useSession();
  const { palette } = useTheme();
  const [items, setItems] = useState<Note[] | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    call<{ items: Note[] }>("/v1/notifications")
      .then((body) => setItems(body.items))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Alerts unavailable"));
  }, [call]);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  async function mark(id: string) {
    await call(`/v1/notifications/${id}/read`, { method: "POST" });
    load();
  }

  return (
    <Screen>
      <ScrollView>
        <Banner />
        <Title>Alerts</Title>
        {error ? <Message text={error} tone="bad" /> : null}
        {!items && !error ? <Loading /> : null}
        {items?.map((item) => (
          <Pressable key={item.id} accessibilityRole="button" accessibilityLabel={item.title} onPress={() => mark(item.id)}>
            <Text style={{ color: palette.ink, fontSize: 18, marginTop: 12 }}>{item.read ? item.title : `• ${item.title}`}</Text>
            <Text style={{ color: palette.muted }}>{item.body}</Text>
          </Pressable>
        ))}
      </ScrollView>
    </Screen>
  );
}
