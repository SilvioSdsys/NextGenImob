import { View, Text, TouchableOpacity, StyleSheet } from "react-native";
import type { Lead } from "../../types/leads";
import { SOURCE_LABELS } from "../../types/leads";
import { formatRelativeShort, isLeadOverdue, getInitials, stringToColor } from "../../lib/leads-utils";
import { ScoreBadge } from "../common/ScoreBadge";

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

interface LeadListItemProps {
  lead: Lead;
  onPress: () => void;
}

export function LeadListItem({ lead, onPress }: LeadListItemProps) {
  const overdue = isLeadOverdue(lead, 24);
  const initials = getInitials(lead.name);
  const avatarColor = stringToColor(lead.name);
  const tags = lead.tags?.slice(0, 2) ?? [];
  const moreTags = (lead.tags?.length ?? 0) > 2;

  return (
    <TouchableOpacity style={styles.row} onPress={onPress} activeOpacity={0.7}>
      <View style={[styles.avatar, { backgroundColor: avatarColor }]}>
        <Text style={styles.avatarText}>{initials}</Text>
      </View>
      <View style={styles.body}>
        <View style={styles.topRow}>
          <Text style={styles.name} numberOfLines={1}>
            {lead.name}
          </Text>
          <View style={styles.badges}>
            {lead.score_label && <ScoreBadge scoreLabel={lead.score_label} small />}
          </View>
          <Text style={styles.time}>{formatRelativeShort(lead.created_at)}</Text>
        </View>
        <View style={styles.secondRow}>
          <Text style={styles.source}>
            {SOURCE_ICON[lead.source] ?? "•"} {SOURCE_LABELS[lead.source]}
          </Text>
          {tags.length > 0 && (
            <Text style={styles.tags} numberOfLines={1}>
              {tags.join(" ")}
              {moreTags ? " +" + (lead.tags!.length - 2) : ""}
            </Text>
          )}
          {overdue && <Text style={styles.overdueIcon}>⚠️</Text>}
        </View>
      </View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: "row",
    alignItems: "center",
    paddingVertical: 12,
    paddingHorizontal: 16,
    borderBottomWidth: 1,
    borderBottomColor: "#f1f5f9",
    minHeight: 72,
  },
  avatar: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
    marginRight: 12,
  },
  avatarText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "700",
  },
  body: {
    flex: 1,
    minWidth: 0,
  },
  topRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    marginBottom: 4,
  },
  name: {
    flex: 1,
    fontSize: 16,
    fontWeight: "600",
    color: "#0f172a",
    minWidth: 0,
  },
  badges: {
    flexDirection: "row",
  },
  time: {
    fontSize: 12,
    color: "#94a3b8",
  },
  secondRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
  },
  source: {
    fontSize: 13,
    color: "#64748b",
  },
  tags: {
    fontSize: 12,
    color: "#64748b",
    flex: 1,
  },
  overdueIcon: {
    fontSize: 14,
  },
});
