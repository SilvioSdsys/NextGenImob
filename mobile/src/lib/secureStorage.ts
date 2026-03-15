/**
 * Armazenamento seguro: SecureStore no native, localStorage na web
 * (expo-secure-store não funciona no navegador)
 */
import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";

const REFRESH_TOKEN_KEY = "refresh_token";

export async function getRefreshToken(): Promise<string | null> {
  if (Platform.OS === "web") {
    try {
      return typeof localStorage !== "undefined" ? localStorage.getItem(REFRESH_TOKEN_KEY) : null;
    } catch {
      return null;
    }
  }
  return SecureStore.getItemAsync(REFRESH_TOKEN_KEY);
}

export async function setRefreshToken(value: string): Promise<void> {
  if (Platform.OS === "web") {
    try {
      if (typeof localStorage !== "undefined") localStorage.setItem(REFRESH_TOKEN_KEY, value);
    } catch {
      // ignore
    }
    return;
  }
  await SecureStore.setItemAsync(REFRESH_TOKEN_KEY, value);
}

export async function removeRefreshToken(): Promise<void> {
  if (Platform.OS === "web") {
    try {
      if (typeof localStorage !== "undefined") localStorage.removeItem(REFRESH_TOKEN_KEY);
    } catch {
      // ignore
    }
    return;
  }
  await SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY);
}
