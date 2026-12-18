import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";

import { useTheme } from "./theme";

export function money(cents: number): string {
  return (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
}

export function Screen({ children }: { children: React.ReactNode }) {
  const { palette } = useTheme();
  return <View style={[styles.screen, { backgroundColor: palette.background }]}>{children}</View>;
}

export function Banner() {
  const { palette } = useTheme();
  return (
    <Text style={[styles.banner, { color: palette.copper }]} accessibilityRole="text">
      Synthetic demo. Not a bank. No real money moves.
    </Text>
  );
}

export function Title({ children }: { children: string }) {
  const { palette } = useTheme();
  return <Text style={[styles.title, { color: palette.ink }]}>{children}</Text>;
}

export function Field({
  label,
  value,
  onChangeText,
  secureTextEntry,
  keyboardType,
  placeholder,
}: {
  label: string;
  value: string;
  onChangeText: (value: string) => void;
  secureTextEntry?: boolean;
  keyboardType?: "default" | "email-address" | "decimal-pad" | "number-pad";
  placeholder?: string;
}) {
  const { palette } = useTheme();
  return (
    <View style={styles.field}>
      <Text style={{ color: palette.muted }}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        value={value}
        onChangeText={onChangeText}
        secureTextEntry={secureTextEntry}
        keyboardType={keyboardType}
        placeholder={placeholder}
        placeholderTextColor={palette.muted}
        autoCapitalize="none"
        style={[styles.input, { color: palette.ink, borderColor: palette.line, backgroundColor: palette.card }]}
      />
    </View>
  );
}

export function Button({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) {
  const { palette } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      disabled={disabled}
      onPress={onPress}
      style={[styles.button, { backgroundColor: palette.copper, opacity: disabled ? 0.6 : 1 }]}
    >
      <Text style={styles.buttonText}>{label}</Text>
    </Pressable>
  );
}

export function Card({ children, onPress }: { children: React.ReactNode; onPress?: () => void }) {
  const { palette } = useTheme();
  const body = <View style={[styles.card, { backgroundColor: palette.card, borderColor: palette.line }]}>{children}</View>;
  if (!onPress) return body;
  return (
    <Pressable accessibilityRole="button" onPress={onPress}>
      {body}
    </Pressable>
  );
}

export function Message({ text, tone }: { text: string; tone?: "bad" | "good" }) {
  const { palette } = useTheme();
  const color = tone === "bad" ? palette.bad : tone === "good" ? palette.good : palette.muted;
  return <Text style={{ color, marginBottom: 12 }}>{text}</Text>;
}

export function Loading() {
  const { palette } = useTheme();
  return <ActivityIndicator color={palette.copper} style={{ marginTop: 24 }} />;
}

const styles = StyleSheet.create({
  screen: { flex: 1, padding: 20, width: "100%", maxWidth: 480, alignSelf: "center" },
  banner: { fontSize: 13, marginBottom: 8, letterSpacing: 0.2 },
  title: { fontFamily: "Georgia", fontSize: 32, marginBottom: 16 },
  field: { marginBottom: 12 },
  input: { borderWidth: 1, borderRadius: 12, paddingHorizontal: 12, paddingVertical: 12, marginTop: 6, fontSize: 16 },
  button: { borderRadius: 999, paddingVertical: 14, alignItems: "center", marginTop: 8 },
  buttonText: { color: "#fffaf3", fontWeight: "700" },
  card: { borderWidth: 1, borderRadius: 18, padding: 16, marginBottom: 12 },
});
