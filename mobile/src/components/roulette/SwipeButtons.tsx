import { useCallback } from "react";
import { View, Text, TouchableOpacity, StyleSheet, ActivityIndicator } from "react-native";
import { GestureDetector, Gesture } from "react-native-gesture-handler";
import Animated, {
  useSharedValue,
  useAnimatedStyle,
  withSpring,
  runOnJS,
} from "react-native-reanimated";
import * as Haptics from "expo-haptics";
import type { RouletteAssignment } from "../../types/leads";
import { RouletteCard } from "./RouletteCard";

const THRESHOLD = 80;
const SPRING_CONFIG = { damping: 15, stiffness: 150 };

interface SwipeButtonsProps {
  assignment: RouletteAssignment;
  onAccept: () => void;
  onReject: () => void;
  isAccepting: boolean;
  isRejecting: boolean;
}

export function SwipeButtons({
  assignment,
  onAccept,
  onReject,
  isAccepting,
  isRejecting,
}: SwipeButtonsProps) {
  const translateX = useSharedValue(0);
  const loadingAction = isAccepting ? "accept" : isRejecting ? "reject" : null;

  const panGesture = Gesture.Pan()
    .onUpdate((e) => {
      translateX.value = e.translationX;
    })
    .onEnd((e) => {
      const tx = translateX.value;
      if (tx > THRESHOLD) {
        runOnJS(Haptics.impactAsync)(Haptics.ImpactFeedbackStyle.Medium);
        runOnJS(onAccept)();
        translateX.value = withSpring(0, SPRING_CONFIG);
      } else if (tx < -THRESHOLD) {
        runOnJS(Haptics.impactAsync)(Haptics.ImpactFeedbackStyle.Medium);
        runOnJS(onReject)();
        translateX.value = withSpring(0, SPRING_CONFIG);
      } else {
        translateX.value = withSpring(0, SPRING_CONFIG);
      }
    });

  const cardStyle = useAnimatedStyle(() => {
    const tx = translateX.value;
    const green = Math.min(1, Math.max(0, tx / 120)) * 0.12;
    const red = Math.min(1, Math.max(0, -tx / 120)) * 0.12;
    const r = Math.round(34 * green + 220 * red);
    const g = Math.round(197 * green + 38 * red);
    const b = Math.round(94 * green + 38 * red);
    return {
      transform: [{ translateX: tx }],
      backgroundColor: `rgba(${r},${g},${b},${green + red})`,
    };
  });

  const leftIconStyle = useAnimatedStyle(() => ({
    opacity: Math.min(1, Math.max(0, translateX.value / 60)),
  }));

  const rightIconStyle = useAnimatedStyle(() => ({
    opacity: Math.min(1, Math.max(0, -translateX.value / 60)),
  }));

  const disabled = isAccepting || isRejecting;

  return (
    <View style={styles.container}>
      <View style={styles.cardWrap}>
        <Animated.View style={[styles.leftIcon, leftIconStyle]}>
          <Text style={styles.iconText}>✓</Text>
        </Animated.View>
        <Animated.View style={[styles.rightIcon, rightIconStyle]}>
          <Text style={styles.iconText}>✗</Text>
        </Animated.View>
        <GestureDetector gesture={panGesture}>
          <Animated.View style={[styles.cardInner, cardStyle]}>
            <RouletteCard assignment={assignment} />
          </Animated.View>
        </GestureDetector>
      </View>
      <Text style={styles.hint}>← deslize para recusar / aceitar →</Text>
      <View style={styles.buttons}>
        <TouchableOpacity
          style={[styles.btn, styles.rejectBtn, disabled && styles.btnDisabled]}
          onPress={onReject}
          disabled={disabled}
          activeOpacity={0.8}
        >
          {loadingAction === "reject" ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.btnText}>✗ RECUSAR</Text>
          )}
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.btn, styles.acceptBtn, disabled && styles.btnDisabled]}
          onPress={onAccept}
          disabled={disabled}
          activeOpacity={0.8}
        >
          {loadingAction === "accept" ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.btnText}>ACEITAR ✓</Text>
          )}
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    width: "100%",
    alignItems: "center",
  },
  cardWrap: {
    width: "100%",
    position: "relative",
    marginBottom: 12,
  },
  cardInner: {
    borderRadius: 16,
    overflow: "hidden",
  },
  leftIcon: {
    position: "absolute",
    left: 16,
    top: 0,
    bottom: 0,
    justifyContent: "center",
    zIndex: 1,
  },
  rightIcon: {
    position: "absolute",
    right: 16,
    top: 0,
    bottom: 0,
    justifyContent: "center",
    zIndex: 1,
  },
  iconText: {
    fontSize: 32,
    fontWeight: "700",
    color: "#fff",
  },
  hint: {
    fontSize: 12,
    color: "#94a3b8",
    marginBottom: 16,
  },
  buttons: {
    flexDirection: "row",
    gap: 12,
    width: "100%",
    justifyContent: "center",
  },
  btn: {
    minHeight: 64,
    flex: 1,
    maxWidth: 160,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 16,
    paddingHorizontal: 20,
  },
  rejectBtn: {
    backgroundColor: "#dc2626",
  },
  acceptBtn: {
    backgroundColor: "#16a34a",
  },
  btnDisabled: {
    opacity: 0.7,
  },
  btnText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "700",
  },
});
