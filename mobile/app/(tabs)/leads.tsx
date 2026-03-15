import { useState, useCallback } from "react";
import { View, Text, FlatList, StyleSheet, RefreshControl, TouchableOpacity } from "react-native";
import { useRouter } from "expo-router";
import * as Haptics from "expo-haptics";
import { useLeads } from "../../src/hooks/useLeads";
import { isOverdueBannerDismissed, setOverdueBannerDismissed } from "../../src/lib/mmkv";
import { isLeadOverdue } from "../../src/lib/leads-utils";
import type { Lead, LeadStage } from "../../src/types/leads";
import { StageFilterBar } from "../../src/components/leads/StageFilterBar";
import { LeadListItem } from "../../src/components/leads/LeadListItem";
import { OverdueAlert } from "../../src/components/common/OverdueAlert";

const ITEM_HEIGHT = 72;

function countByStage(
  leads: Lead[],
  selectedStage: LeadStage | "all",
  total: number
): Record<LeadStage | "all", number> {
  const counts: Record<string, number> = { all: total };
  const stages: (LeadStage | "all")[] = [
    "new",
    "contacted",
    "qualified",
    "visit_scheduled",
    "proposal",
    "negotiating",
    "won",
    "lost",
  ];
  for (const s of stages) {
    if (s === "all") continue;
    if (selectedStage === "all") {
      counts[s] = leads.filter((l) => l.stage === s).length;
    } else {
      counts[s] = selectedStage === s ? leads.length : 0;
    }
  }
  return counts as Record<LeadStage | "all", number>;
}

export default function LeadsTab() {
  const router = useRouter();
  const [stage, setStage] = useState<LeadStage | "all">("all");
  const [overdueDismissed, setOverdueDismissed] = useState(isOverdueBannerDismissed());

  const {
    leads,
    total,
    isLoading,
    isError,
    error,
    refetch,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
  } = useLeads(stage);

  const counts = countByStage(leads, stage, total);
  const overdueLeads = leads.filter((l) => isLeadOverdue(l, 24));
  const showOverdueBanner = overdueLeads.length > 0 && !overdueDismissed;

  const onRefresh = useCallback(() => {
    Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light).catch(() => {});
    refetch().catch(() => {});
  }, [refetch]);

  const handleDismissBanner = useCallback(() => {
    setOverdueBannerDismissed();
    setOverdueDismissed(true);
  }, []);

  const renderItem = useCallback(
    ({ item }: { item: Lead }) => (
      <LeadListItem lead={item} onPress={() => router.push(`/lead/${item.id}`)} />
    ),
    [router]
  );

  const keyExtractor = useCallback((item: Lead) => String(item.id), []);

  const getItemLayout = useCallback(
    (_: unknown, index: number) => ({
      length: ITEM_HEIGHT,
      offset: ITEM_HEIGHT * index,
      index,
    }),
    []
  );

  const ListEmpty = useCallback(
    () => (
      <View style={styles.empty}>
        <Text style={styles.emptyText}>Nenhum lead aqui</Text>
        <TouchableOpacity style={styles.emptyBtn} onPress={() => setStage("all")}>
          <Text style={styles.emptyBtnText}>Limpar filtro</Text>
        </TouchableOpacity>
      </View>
    ),
    []
  );

  const ListFooter = useCallback(
    () =>
      isFetchingNextPage ? (
        <View style={styles.footer}>
          <Text style={styles.footerText}>Carregando...</Text>
        </View>
      ) : null,
    [isFetchingNextPage]
  );

  const showError = isError && !isLoading;
  const errorMessage =
    error && typeof (error as { message?: string }).message === "string"
      ? (error as { message: string }).message
      : "Falha ao carregar leads. Verifique a rede.";

  return (
    <View style={styles.container}>
      <StageFilterBar selectedStage={stage} counts={counts} onSelect={setStage} />
      {showOverdueBanner && (
        <OverdueAlert
          count={overdueLeads.length}
          onPress={() => setStage("all")}
          onDismiss={handleDismissBanner}
        />
      )}
      {showError ? (
        <View style={styles.errorBox}>
          <Text style={styles.errorText}>{errorMessage}</Text>
          <TouchableOpacity style={styles.emptyBtn} onPress={() => refetch().catch(() => {})}>
            <Text style={styles.emptyBtnText}>Tentar de novo</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <FlatList
          data={leads}
          renderItem={renderItem}
          keyExtractor={keyExtractor}
          getItemLayout={getItemLayout}
          initialNumToRender={10}
          maxToRenderPerBatch={10}
          windowSize={5}
          ListEmptyComponent={isLoading ? null : ListEmpty}
          ListFooterComponent={ListFooter}
          onEndReached={() => hasNextPage && fetchNextPage().catch(() => {})}
          onEndReachedThreshold={0.3}
          refreshControl={
            <RefreshControl refreshing={isLoading} onRefresh={onRefresh} />
          }
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#fff",
  },
  empty: {
    padding: 48,
    alignItems: "center",
  },
  emptyText: {
    fontSize: 16,
    color: "#64748b",
    marginBottom: 16,
  },
  emptyBtn: {
    paddingVertical: 10,
    paddingHorizontal: 20,
    backgroundColor: "#e2e8f0",
    borderRadius: 8,
  },
  emptyBtnText: {
    fontSize: 14,
    fontWeight: "600",
    color: "#475569",
  },
  errorBox: {
    flex: 1,
    padding: 48,
    alignItems: "center",
    justifyContent: "center",
  },
  errorText: {
    fontSize: 16,
    color: "#64748b",
    marginBottom: 16,
    textAlign: "center",
  },
  footer: {
    padding: 16,
    alignItems: "center",
  },
  footerText: {
    fontSize: 14,
    color: "#94a3b8",
  },
});
