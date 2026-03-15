import { View, Text, StyleSheet } from "react-native";
import { format, isToday, isYesterday } from "date-fns";
import { ptBR } from "date-fns/locale";
import type { LeadInteraction } from "../../types/leads";

interface LeadTimelineProps {
  interactions: LeadInteraction[];
}

function formatDateHeader(iso: string): string {
  const d = new Date(iso);
  if (isToday(d)) return "Hoje";
  if (isYesterday(d)) return "Ontem";
  return format(d, "d 'de' MMMM", { locale: ptBR });
}

const TYPE_LABEL: Record<string, string> = {
  note: "Nota",
  call: "Ligação",
  whatsapp: "WhatsApp",
  email: "Email",
  visit: "Visita",
  audio_note: "Nota de voz",
  stage_change: "Stage alterado",
  system: "Sistema",
};

export function LeadTimeline({ interactions }: LeadTimelineProps) {
  const sorted = [...interactions].sort(
    (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
  );

  let lastDate = "";
  const rows: { type: "date" | "item"; date?: string; item?: LeadInteraction }[] = [];
  for (const i of sorted) {
    const d = formatDateHeader(i.created_at);
    if (d !== lastDate) {
      rows.push({ type: "date", date: d });
      lastDate = d;
    }
    rows.push({ type: "item", item: i });
  }

  return (
    <View style={styles.container}>
      {rows.map((row, idx) =>
        row.type === "date" ? (
          <Text key={`d-${idx}`} style={styles.dateHeader}>
            {row.date}
          </Text>
        ) : (
          <View key={row.item!.id} style={styles.item}>
            <Text style={styles.time}>
              {format(new Date(row.item!.created_at), "HH:mm")}
            </Text>
            <View style={styles.bubble}>
              <Text style={styles.typeLabel}>{TYPE_LABEL[row.item!.type] ?? row.item!.type}</Text>
              <Text style={styles.body} numberOfLines={5}>
                {row.item!.body ?? row.item!.transcription_text ?? "—"}
              </Text>
            </View>
          </View>
        )
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    gap: 12,
  },
  dateHeader: {
    fontSize: 13,
    fontWeight: "700",
    color: "#64748b",
    marginTop: 8,
    marginBottom: 4,
  },
  item: {
    flexDirection: "row",
    gap: 10,
    alignItems: "flex-start",
  },
  time: {
    fontSize: 12,
    color: "#94a3b8",
    width: 36,
  },
  bubble: {
    flex: 1,
    backgroundColor: "#f8fafc",
    borderRadius: 10,
    padding: 12,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  typeLabel: {
    fontSize: 12,
    fontWeight: "600",
    color: "#475569",
    marginBottom: 4,
  },
  body: {
    fontSize: 14,
    color: "#0f172a",
    lineHeight: 20,
  },
});
