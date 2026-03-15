import { useEffect } from "react";
import { View, Text, StyleSheet } from "react-native";
import Svg, { Circle } from "react-native-svg";
import Animated, {
  useSharedValue,
  useAnimatedProps,
  withTiming,
  withRepeat,
  withSequence,
  Easing,
  interpolateColor,
} from "react-native-reanimated";

const AnimatedCircle = Animated.createAnimatedComponent(Circle);

interface CountdownCircleProps {
  totalSeconds: number;
  secondsLeft: number;
  size?: number;
}

const STROKE = 8;
const GREEN = "#22c55e";
const AMBER = "#f59e0b";
const RED = "#ef4444";

export function CountdownCircle({ totalSeconds, secondsLeft, size = 160 }: CountdownCircleProps) {
  const radius = (size - STROKE) / 2;
  const circumference = 2 * Math.PI * radius;
  const progress = totalSeconds > 0 ? secondsLeft / totalSeconds : 0;
  const strokeOffset = circumference * (1 - progress);

  const animatedOffset = useSharedValue(circumference * (1 - progress));
  const scale = useSharedValue(1);

  useEffect(() => {
    animatedOffset.value = withTiming(circumference * (1 - progress), { duration: 500 });
  }, [progress, circumference, animatedOffset]);

  useEffect(() => {
    if (secondsLeft > 0 && secondsLeft <= 30) {
      scale.value = withRepeat(
        withSequence(
          withTiming(1.05, { duration: 500, easing: Easing.inOut(Easing.ease) }),
          withTiming(1, { duration: 500, easing: Easing.inOut(Easing.ease) })
        ),
        -1,
        true
      );
    } else {
      scale.value = withTiming(1);
    }
  }, [secondsLeft, scale]);

  const color = secondsLeft > 60 ? GREEN : secondsLeft > 30 ? AMBER : RED;
  const animatedProps = useAnimatedProps(() => ({
    strokeDashoffset: animatedOffset.value,
  }));

  return (
    <View style={[styles.wrapper, { width: size, height: size }]}>
      <Svg width={size} height={size} style={StyleSheet.absoluteFill}>
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke="#e2e8f0"
          strokeWidth={STROKE}
          fill="transparent"
        />
        <AnimatedCircle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={color}
          strokeWidth={STROKE}
          fill="transparent"
          strokeDasharray={circumference}
          strokeLinecap="round"
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          animatedProps={animatedProps}
        />
      </Svg>
      <View style={styles.center}>
        <Text style={[styles.seconds, { fontSize: size * 0.2 }]}>{secondsLeft}</Text>
        <Text style={styles.label}>seg restantes</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    alignItems: "center",
    justifyContent: "center",
  },
  center: {
    alignItems: "center",
    justifyContent: "center",
    position: "absolute",
  },
  seconds: {
    fontWeight: "700",
    color: "#0f172a",
  },
  label: {
    fontSize: 12,
    color: "#64748b",
    marginTop: 2,
  },
});
