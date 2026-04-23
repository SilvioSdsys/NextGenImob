/** Tipos consolidados — API /ai e /analytics (feature analytics_ai). */

export type LeadTemperature = "cold" | "warm" | "hot" | "urgent";
export type Sentiment = "very_positive" | "positive" | "neutral" | "negative" | "very_negative";

export interface AILeadScore {
  id?: number;
  tenant_id?: number;
  lead_id: number;
  score: number;
  temperature: LeadTemperature | string;
  feature_vector?: Record<string, number> | Record<string, unknown> | null;
  model_version?: string | null;
  scored_at: string;
}

export type AIModelStatus =
  | {
      status: "no_model";
      message: string;
      version?: undefined;
      accuracy?: undefined;
      trained_on_count?: undefined;
      created_at?: undefined;
    }
  | {
      status: "active";
      version: string;
      accuracy: number | null;
      trained_on_count: number | null;
      created_at: string;
      message?: undefined;
    };

export interface TrainModelResponse {
  task_id: string;
  message: string;
}

/** Alias legado — resposta da API de alertas de sentimento */
export interface SentimentAlertDTO {
  id: number;
  tenant_id: number;
  lead_id: number;
  interaction_id: number;
  sentiment: string;
  confidence: number;
  summary: string | null;
  detected_signals: string[] | null;
  alert_sent: boolean;
  alert_sent_at: string | null;
  created_at: string;
}

export type SentimentAlert = SentimentAlertDTO;

export interface AILeadScoreDTO {
  tenant_id: number;
  lead_id: number;
  score: number;
  temperature: string;
  feature_vector?: Record<string, unknown> | null;
  model_version?: string | null;
  scored_at: string;
}

export interface AttendanceAuditDTO {
  id: number;
  tenant_id: number;
  lead_id: number;
  user_id: number;
  interaction_id: number;
  overall_score: number;
  score_greeting: number | null;
  score_qualification: number | null;
  score_pitch: number | null;
  score_objection: number | null;
  score_next_step: number | null;
  feedback: string | null;
  improvement_tips: string[] | null;
  created_at: string;
}

export type AttendanceAudit = AttendanceAuditDTO;

export interface SentimentSummaryResponse {
  distribution: Record<string, number>;
  at_risk_leads: { lead_id: number; summary: string | null; detected_signals: unknown }[];
  period: string;
}

export type SentimentSummary = SentimentSummaryResponse;

export interface AttendanceRankingEntry {
  user_id: number;
  avg_score: number;
  audits_count: number;
  avg_qualification: number | null;
  avg_pitch: number | null;
}

export interface WeeklyForecastPoint {
  ds: string;
  yhat: number;
  yhat_lower: number;
  yhat_upper: number;
}

export interface ForecastResponse {
  forecast_vgv_90d: number;
  confidence: "low" | "medium" | "high";
  data_points: number;
  weekly_forecast: WeeklyForecastPoint[];
  modelo_usado: "prophet" | "linear_regression" | "insufficient_data";
  message?: string;
}
