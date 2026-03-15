import { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
} from "react-native";
import { useRouter } from "expo-router";
import axios from "axios";
import { useAuthStore } from "../../src/store/auth";

const GAMCONVERSAO_LOGIN_URL = `${(process.env.EXPO_PUBLIC_GAMCONVERSAO_URL ?? "http://localhost:8001/api/v1").replace(/\/$/, "")}/auth/login`;

interface LoginResponse {
  access_token: string;
  refresh_token?: string;
  user?: {
    id?: number;
    email?: string;
    user_id?: number;
    tenant_id?: number;
    permissions?: string[];
  };
}

export default function LoginScreen() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const login = useAuthStore((s) => s.login);

  const handleSubmit = async () => {
    setError(null);
    setLoading(true);
    try {
      const { data } = await axios.post<LoginResponse>(GAMCONVERSAO_LOGIN_URL, {
        email,
        password,
      }, { timeout: 10_000 });
      const refreshToken = data.refresh_token ?? "";
      const u = data.user;
      await login(data.access_token, refreshToken, {
        email: u?.email ?? email,
        user_id: u?.user_id ?? u?.id ?? 0,
        tenant_id: u?.tenant_id ?? 0,
        permissions: u?.permissions ?? [],
      });
      router.replace("/(tabs)");
    } catch (err: unknown) {
      let msg = "Falha ao fazer login. Verifique email e senha.";
      if (axios.isAxiosError(err)) {
        if (!err.response) {
          msg =
            "Não foi possível conectar ao servidor. Celular e PC na mesma rede Wi‑Fi? Backend e mock (portas 8000 e 8001) estão rodando no PC?";
        } else if (err.response.status === 401) {
          const detail = err.response.data?.detail;
          if (typeof detail === "object" && detail?.error === "invalid_credentials") {
            msg = "Email ou senha incorretos.";
          } else if (typeof detail === "string") {
            msg = detail;
          }
        } else if (typeof err.response.data?.detail === "string") {
          msg = err.response.data.detail;
        }
      }
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === "ios" ? "padding" : "height"}
      style={styles.container}
    >
      <View style={styles.box}>
        <Text style={styles.title}>Login</Text>
        <TextInput
          style={styles.input}
          placeholder="Email"
          placeholderTextColor="#999"
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoComplete="email"
          editable={!loading}
        />
        <TextInput
          style={styles.input}
          placeholder="Senha"
          placeholderTextColor="#999"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="password"
          editable={!loading}
        />
        {error ? <Text style={styles.error}>{error}</Text> : null}
        <TouchableOpacity
          style={[styles.button, loading && styles.buttonDisabled]}
          onPress={handleSubmit}
          disabled={loading}
        >
          {loading ? (
            <ActivityIndicator color="#fff" />
          ) : (
            <Text style={styles.buttonText}>Entrar</Text>
          )}
        </TouchableOpacity>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: "center",
    padding: 24,
    backgroundColor: "#f5f5f5",
  },
  box: {
    backgroundColor: "#fff",
    borderRadius: 12,
    padding: 24,
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 8,
    elevation: 3,
  },
  title: {
    fontSize: 24,
    fontWeight: "700",
    marginBottom: 24,
  },
  input: {
    borderWidth: 1,
    borderColor: "#ddd",
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    marginBottom: 16,
  },
  error: {
    color: "#c00",
    marginBottom: 16,
  },
  button: {
    backgroundColor: "#2563eb",
    borderRadius: 8,
    padding: 14,
    alignItems: "center",
  },
  buttonDisabled: {
    opacity: 0.7,
  },
  buttonText: {
    color: "#fff",
    fontSize: 16,
    fontWeight: "600",
  },
});
