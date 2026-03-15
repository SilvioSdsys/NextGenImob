import { View, Text, TouchableOpacity, StyleSheet } from "react-native";
import type { LeadDetail } from "../../types/leads";
import { STAGE_CONFIG, STAGE_ORDER } from "../../types/leads";
import { StageBadge } from "../common/StageBadge";
import { ScoreBadge } from "../common/ScoreBadge";

interface LeadDetailHeaderProps {
  lead: LeadDetail;
  onRevealPhone?: () => void;
  onRevealEmail?: () => void;
}

export function LeadDetailHeader({ lead }: LeadDetailHeaderProps) {
  return (
    <View style={styles.container}>
      <View style={styles.stageRow}>
        {STAGE_ORDER.map((s) => (
          <View key={s} style={styles.stageDot}>
            <View
              style={[
                styles.dot,
                lead.stage === s && styles.dotActive,
                { backgroundColor: lead.stage === s ? STAGE_CONFIG[s]?.text ?? "#334155" : "#cbd5e1" },
              ]}
            />
          </View>
        ))}
      </View>
      <View style={styles.row}>
        <Text style={styles.label}>📞</Text>
        <Text style={styles.value}>{lead.phone_masked ?? "—"}</Text>
        <TouchableOpacity style={styles.revealBtn}>
          <Text style={styles.revealBtnText}>Revelar</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.row}>
        <Text style={styles.label}>📧</Text>
        <Text style={styles.value}>{lead.email_masked ?? "—"}</Text>
        <TouchableOpacity style={styles.revealBtn}>
          <Text style={styles.revealBtnText}>Revelar</Text>
        </TouchableOpacity>
      </View>
      <View style={styles.tagsRow}>
        {(lead.tags ?? []).map((t) => (
          <View key={t} style={styles.tag}>
            <Text style={styles.tagText}>{t}</Text>
          </View>
        ))}
      </View>
      {lead.score_label && (
        <View style={styles.scoreRow}>
          <ScoreBadge scoreLabel={lead.score_label} />
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    padding: 16,
  },
  stageRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 4,
    marginBottom: 12,
  },
  stageDot: {
    width: 24,
    height: 24,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: "#e2e8f0",
    alignItems: "center",
    justifyContent: "center",
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  dotActive: {
    width: 10,
    height: 10,
    borderRadius: 5,
  },
  row: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 8,
    gap: 8,
  },
  label: {
    fontSize: 14,
  },
  value: {
    flex: 1,
    fontSize: 14,
    color: "#475569",
  },
  revealBtn: {
    paddingVertical: 4,
    paddingHorizontal: 10,
    backgroundColor: "#e2e8f0",
    borderRadius: 6,
  },
  revealBtnText: {
    fontSize: 12,
    fontWeight: "600",
    color: "#475569",
  },
  tagsRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
    marginTop: 8,
  },
  tag: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    backgroundColor: "#f1f5f9",
    borderRadius: 6,
  },
  tagText: {
    fontSize: 12,
    color: "#475569",
  },
  scoreRow: {
    marginTop: 8,
  },
});
