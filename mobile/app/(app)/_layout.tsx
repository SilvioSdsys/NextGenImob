import { useEffect } from "react";
import { Redirect } from "expo-router";

export default function AppLayout() {
  return <Redirect href="/(tabs)" />;
}
