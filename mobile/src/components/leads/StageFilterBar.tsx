import { ScrollView, Text, TouchableOpacity, StyleSheet } from "react-native";
import type { LeadStage } from "../../types/leads";
import { STAGE_ORDER, STAGE_CONFIG } from "../../types/leads";

interface StageFilterBarProps {
  selectedStage: LeadStage | "all";
  counts: Record<LeadStage | "all", number>;
  onSelect: (stage: LeadStage | "all") => void;
}

export function StageFilterBar({ selectedStage, counts, onSelect }: StageFilterBarProps) {
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={styles.container}
    >
      <TouchableOpacity
        style={[styles.chip, selectedStage === "all" && styles.chipSelected]}
        onPress={() => onSelect("all")}
      >
        <Text style={[styles.chipText, selectedStage === "all" && styles.chipTextSelected]}>
          Todos
        </Text>
        {counts.all > 0 && (
          <Text style={[styles.badge, selectedStage === "all" && styles.badgeSelected]}>
            {counts.all}
          </Text>
        )}
      </TouchableOpacity>
      {STAGE_ORDER.filter((s) => s !== "won" && s !== "lost").map((stage) => {
        const config = STAGE_CONFIG[stage];
        const count = counts[stage] ?? 0;
        const selected = selectedStage === stage;
        return (
          <TouchableOpacity
            key={stage}
            style={[styles.chip, selected && styles.chipSelected]}
            onPress={() => onSelect(stage)}
          >
            <Text style={[styles.chipText, selected && styles.chipTextSelected]} numberOfLines={1}>
              {config.label}
            </Text>
            {count > 0 && (
              <Text style={[styles.badge, selected && styles.badgeSelected]}>{count}</Text>
            )}
          </TouchableOpacity>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: "row",
    gap: 8,
    paddingVertical: 12,
    paddingHorizontal: 16,
  },
  chip: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 20,
    backgroundColor: "#e2e8f0",
    gap: 6,
  },
  chipSelected: {
    backgroundColor: "#2563eb",
  },
  chipText: {
    fontSize: 13,
    color: "#475569",
    fontWeight: "500",
  },
  chipTextSelected: {
    color: "#fff",
  },
  badge: {
    fontSize: 11,
    color: "#64748b",
    fontWeight: "700",
    minWidth: 18,
    textAlign: "center",
  },
  badgeSelected: {
    color: "rgba(255,255,255,0.9)",
  },
});
