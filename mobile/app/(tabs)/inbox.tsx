import { View, Text, StyleSheet } from "react-native";

export default function InboxTab() {
  return (
    <View style={styles.container}>
      <Text style={styles.text}>Inbox — notificações e mensagens</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "#fff",
  },
  text: {
    fontSize: 16,
    color: "#64748b",
  },
});
