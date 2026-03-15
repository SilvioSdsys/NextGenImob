import { useEffect, useState } from "react";
import NetInfo from "@react-native-community/netinfo";

export function useNetworkStatus(): boolean {
  const [isConnected, setIsConnected] = useState(true);

  useEffect(() => {
    const unsubscribe = NetInfo.addEventListener((state) => {
      setIsConnected(
        state.isConnected === true && state.isInternetReachable !== false
      );
    });
    return unsubscribe;
  }, []);

  return isConnected;
}
