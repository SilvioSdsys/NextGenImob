import { View, Text, StyleSheet } from "react-native";
import { SCORE_CONFIG } from "../../types/leads";
import type { ScoreLabel } from "../../types/leads";

interface ScoreBadgeProps {
  scoreLabel: ScoreLabel | null;
  small?: boolean;
}

const EMOJI: Record<ScoreLabel, string> = {
  hot: "🔥",
  warm: "🌤️",
  cold: "❄️",
};

export function ScoreBadge({ scoreLabel, small }: ScoreBadgeProps) {
  if (!scoreLabel) return null;
  const config = SCORE_CONFIG[scoreLabel];
  if (!config) return null;
  return (
    <View style={[styles.badge, small && styles.small]}>
      <Text style={styles.emoji}>{EMOJI[scoreLabel]}</Text>
      <Text style={[styles.text, small && styles.smallText]} numberOfLines={1}>
        {config.label}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 8,
    gap: 4,
  },
  small: {
    paddingHorizontal: 4,
    paddingVertical: 1,
  },
  emoji: {
    fontSize: 12,
  },
  text: {
    fontSize: 12,
    fontWeight: "600",
  },
  smallText: {
    fontSize: 10,
  },
});
