import { View, Text, TouchableOpacity, StyleSheet } from "react-native";

interface OverdueAlertProps {
  count: number;
  onPress: () => void;
  onDismiss?: () => void;
}

export function OverdueAlert({ count, onPress, onDismiss }: OverdueAlertProps) {
  if (count <= 0) return null;
  return (
    <TouchableOpacity style={styles.banner} onPress={onPress} activeOpacity={0.8}>
      <Text style={styles.text}>
        ⚠️ {count} lead{count === 1 ? "" : "s"} sem contato há +24h
      </Text>
      {onDismiss && (
        <TouchableOpacity hitSlop={12} onPress={onDismiss} style={styles.dismiss}>
          <Text style={styles.dismissText}>Dispensar</Text>
        </TouchableOpacity>
      )}
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  banner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    backgroundColor: "#fef2f2",
    paddingVertical: 10,
    paddingHorizontal: 12,
    borderLeftWidth: 4,
    borderLeftColor: "#dc2626",
  },
  text: {
    fontSize: 14,
    color: "#b91c1c",
    fontWeight: "500",
    flex: 1,
  },
  dismiss: {
    paddingVertical: 4,
    paddingHorizontal: 8,
  },
  dismissText: {
    fontSize: 12,
    color: "#b91c1c",
  },
});
