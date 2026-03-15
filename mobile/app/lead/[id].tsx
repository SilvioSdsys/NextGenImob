import { View, Text, ScrollView, StyleSheet, TouchableOpacity } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import { useLeadDetail } from "../../src/hooks/useLeadDetail";
import { LeadDetailHeader } from "../../src/components/leads/LeadDetailHeader";
import { LeadTimeline } from "../../src/components/leads/LeadTimeline";

export default function LeadDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const leadId = id ? parseInt(id, 10) : null;
  const { lead, isLoading, error } = useLeadDetail(leadId);

  if (!leadId) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>ID inválido</Text>
      </View>
    );
  }

  if (isLoading) {
    return (
      <View style={styles.center}>
        <Text style={styles.loading}>Carregando...</Text>
      </View>
    );
  }

  if (error || !lead) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>Erro ao carregar lead.</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <View style={styles.navHeader}>
        <TouchableOpacity onPress={() => router.back()} style={styles.backBtn}>
          <Text style={styles.backBtnText}>←</Text>
        </TouchableOpacity>
        <Text style={styles.navTitle} numberOfLines={1}>{lead.name}</Text>
      </View>
      <View style={styles.header}>
        <LeadDetailHeader lead={lead} />
      </View>
      <ScrollView style={styles.scroll} contentContainerStyle={styles.scrollContent}>
        <LeadTimeline interactions={lead.interactions ?? []} />
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#fff",
  },
  navHeader: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 8,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: "#e2e8f0",
  },
  backBtn: {
    padding: 8,
    marginRight: 8,
  },
  backBtnText: {
    fontSize: 24,
    color: "#0f172a",
  },
  navTitle: {
    flex: 1,
    fontSize: 18,
    fontWeight: "600",
    color: "#0f172a",
  },
  header: {
    borderBottomWidth: 1,
    borderBottomColor: "#e2e8f0",
  },
  scroll: {
    flex: 1,
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 100,
  },
  center: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 24,
  },
  loading: {
    fontSize: 16,
    color: "#64748b",
  },
  error: {
    fontSize: 16,
    color: "#b91c1c",
  },
});
