import { View, Text, StyleSheet } from "react-native";
import type { RouletteAssignment } from "../../types/leads";
import { SOURCE_LABELS, SCORE_CONFIG } from "../../types/leads";
import { ScoreBadge } from "../common/ScoreBadge";

interface RouletteCardProps {
  assignment: RouletteAssignment;
}

const SOURCE_ICON: Record<string, string> = {
  facebook: "📘",
  instagram: "📸",
  vivareal: "🏠",
  zapimoveis: "🏠",
  site: "🌐",
  whatsapp: "💬",
  manual: "✏️",
  indicacao: "👤",
  outro: "•",
};

export function RouletteCard({ assignment }: RouletteCardProps) {
  const icon = SOURCE_ICON[assignment.source] ?? "•";
  const scoreLabel = assignment.score_label;

  return (
    <View style={styles.card}>
      <Text style={styles.name}>{assignment.lead_name}</Text>
      <View style={styles.row}>
        {scoreLabel && (
          <View style={styles.badge}>
            <ScoreBadge scoreLabel={scoreLabel} small />
          </View>
        )}
        <Text style={styles.source}>{icon} {SOURCE_LABELS[assignment.source]}</Text>
      </View>
      <Text style={styles.hint}>Empreendimento Alpha</Text>
      <View style={styles.tags}>
        <Text style={styles.tagsText}>#fgts #urgente</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: "#fff",
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    borderColor: "#e2e8f0",
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.08,
    shadowRadius: 8,
    elevation: 3,
  },
  name: {
    fontSize: 20,
    fontWeight: "700",
    color: "#0f172a",
    marginBottom: 8,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    marginBottom: 4,
  },
  badge: {
    flexDirection: "row",
  },
  source: {
    fontSize: 14,
    color: "#64748b",
  },
  hint: {
    fontSize: 13,
    color: "#94a3b8",
    marginBottom: 8,
  },
  tags: {
    flexDirection: "row",
    flexWrap: "wrap",
  },
  tagsText: {
    fontSize: 12,
    color: "#64748b",
  },
});
