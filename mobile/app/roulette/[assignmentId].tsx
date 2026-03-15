import { useEffect, useState, useCallback } from "react";
import { View, Text, StyleSheet, TouchableOpacity } from "react-native";
import { useLocalSearchParams, useRouter } from "expo-router";
import * as Haptics from "expo-haptics";
import { api } from "../../src/lib/api";
import { calcSecondsLeft } from "../../src/lib/leads-utils";
import type { RouletteAssignment } from "../../src/types/leads";
import { CountdownCircle } from "../../src/components/roulette/CountdownCircle";
import { SwipeButtons } from "../../src/components/roulette/SwipeButtons";
import { useRoulette } from "../../src/hooks/useRoulette";

export default function RouletteScreen() {
  const { assignmentId } = useLocalSearchParams<{ assignmentId: string }>();
  const id = parseInt(assignmentId ?? "0", 10);
  const router = useRouter();
  const [assignment, setAssignment] = useState<RouletteAssignment | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const [expired, setExpired] = useState(false);
  const [timeoutOverlay, setTimeoutOverlay] = useState(false);

  const { acceptLead, rejectLead, isAccepting, isRejecting } = useRoulette(id);

  const loadAssignment = useCallback(async () => {
    if (!id) return;
    try {
      const { data } = await api.get<{ items: RouletteAssignment[] }>("/roulette/queue");
      const found = data.items?.find((a) => a.id === id) ?? null;
      if (found) {
        setAssignment(found);
        const left = calcSecondsLeft(found.expires_at);
        setSecondsLeft(left);
        if (left <= 0) setExpired(true);
      } else {
        setExpired(true);
      }
    } catch {
      setExpired(true);
    }
  }, [id]);

  useEffect(() => {
    loadAssignment();
  }, [loadAssignment]);

  useEffect(() => {
    if (!assignment || expired) return;
    const interval = setInterval(() => {
      const left = calcSecondsLeft(assignment.expires_at);
      setSecondsLeft(left);
      if (left <= 0) {
        setExpired(true);
        Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
        setTimeoutOverlay(true);
        setTimeout(() => {
          router.replace("/(tabs)/leads");
        }, 2000);
      }
    }, 1000);
    return () => clearInterval(interval);
  }, [assignment?.expires_at, expired, router]);

  if (!id) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>ID inválido</Text>
        <TouchableOpacity style={styles.backBtn} onPress={() => router.back()}>
          <Text style={styles.backBtnText}>Voltar</Text>
        </TouchableOpacity>
      </View>
    );
  }

  if (expired && !assignment) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>Este lead expirou</Text>
        <TouchableOpacity style={styles.backBtn} onPress={() => router.replace("/(tabs)/leads")}>
          <Text style={styles.backBtnText}>Voltar</Text>
        </TouchableOpacity>
      </View>
    );
  }

  if (expired && timeoutOverlay) {
    return (
      <View style={styles.overlay}>
        <Text style={styles.overlayTitle}>Tempo esgotado</Text>
        <Text style={styles.overlaySub}>Lead passou ao próximo corretor</Text>
      </View>
    );
  }

  if (expired) {
    return (
      <View style={styles.center}>
        <Text style={styles.error}>Este lead expirou</Text>
        <TouchableOpacity style={styles.backBtn} onPress={() => router.replace("/(tabs)/leads")}>
          <Text style={styles.backBtnText}>Voltar</Text>
        </TouchableOpacity>
      </View>
    );
  }

  if (!assignment) {
    return (
      <View style={styles.center}>
        <Text style={styles.loading}>Carregando...</Text>
      </View>
    );
  }

  const totalSeconds = assignment.timer_seconds ?? 120;

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <TouchableOpacity onPress={() => router.back()}>
          <Text style={styles.backLink}>←</Text>
        </TouchableOpacity>
        <Text style={styles.title}>Novo Lead</Text>
      </View>
      <View style={styles.body}>
        <CountdownCircle totalSeconds={totalSeconds} secondsLeft={secondsLeft} size={160} />
        <View style={styles.cardSection}>
          <SwipeButtons
            assignment={assignment}
            onAccept={acceptLead}
            onReject={() => rejectLead()}
            isAccepting={isAccepting}
            isRejecting={isRejecting}
          />
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#f8fafc",
    paddingTop: 56,
    paddingHorizontal: 20,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 24,
  },
  backLink: {
    fontSize: 24,
    marginRight: 12,
    color: "#0f172a",
  },
  title: {
    fontSize: 20,
    fontWeight: "700",
    color: "#0f172a",
  },
  body: {
    alignItems: "center",
    flex: 1,
  },
  cardSection: {
    width: "100%",
    marginTop: 32,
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
    fontSize: 18,
    color: "#b91c1c",
    marginBottom: 16,
    textAlign: "center",
  },
  backBtn: {
    paddingVertical: 12,
    paddingHorizontal: 24,
    backgroundColor: "#2563eb",
    borderRadius: 8,
  },
  backBtnText: {
    color: "#fff",
    fontWeight: "600",
  },
  overlay: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: "rgba(0,0,0,0.5)",
  },
  overlayTitle: {
    fontSize: 22,
    fontWeight: "700",
    color: "#fff",
    marginBottom: 8,
  },
  overlaySub: {
    fontSize: 16,
    color: "#e2e8f0",
  },
});
