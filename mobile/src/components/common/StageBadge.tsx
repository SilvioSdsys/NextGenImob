import { View, Text, StyleSheet } from "react-native";
import { STAGE_CONFIG } from "../../types/leads";
import type { LeadStage } from "../../types/leads";

interface StageBadgeProps {
  stage: LeadStage;
  small?: boolean;
}

export function StageBadge({ stage, small }: StageBadgeProps) {
  const config = STAGE_CONFIG[stage];
  if (!config) return null;
  return (
    <View style={[styles.badge, { backgroundColor: config.badge }, small && styles.small]}>
      <Text style={[styles.text, { color: config.text }, small && styles.smallText]} numberOfLines={1}>
        {config.label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 12,
    alignSelf: "flex-start",
  },
  small: {
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 8,
  },
  text: {
    fontSize: 12,
    fontWeight: "600",
  },
  smallText: {
    fontSize: 10,
  },
});
