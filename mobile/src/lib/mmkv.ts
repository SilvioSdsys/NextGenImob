import { MMKV } from "react-native-mmkv";

export const storage = new MMKV({
  id: "nextgenimob-leads",
});

export const LEADS_CACHE_PREFIX = "leads_cache_";
export const OVERDUE_BANNER_DISMISSED = "overdue_banner_dismissed";
const OVERDUE_DISMISS_TTL_MS = 60 * 60 * 1000; // 1 hour

export function getLeadsCacheKey(stage: string, userId: number): string {
  return `${LEADS_CACHE_PREFIX}${stage}_${userId}`;
}

export function setLeadsCache(stage: string, userId: number, json: string): void {
  storage.set(getLeadsCacheKey(stage, userId), json);
}

export function getLeadsCache(stage: string, userId: number): string | undefined {
  return storage.getString(getLeadsCacheKey(stage, userId));
}

export function setOverdueBannerDismissed(): void {
  storage.set(OVERDUE_BANNER_DISMISSED, Date.now().toString());
}

export function isOverdueBannerDismissed(): boolean {
  const raw = storage.getString(OVERDUE_BANNER_DISMISSED);
  if (!raw) return false;
  const t = parseInt(raw, 10);
  if (Number.isNaN(t)) return false;
  return Date.now() - t < OVERDUE_DISMISS_TTL_MS;
}
