import type {
  BanditAnalytics,
  Campaign,
  CampaignInput,
  EvaluationReport,
  Intent,
  MatchResult,
  Negotiation,
} from "@/types";
import { sampleApi } from "./sample/api";

export interface Api {
  parseOffer(text: string): Promise<CampaignInput>;
  createCampaign(input: CampaignInput): Promise<Campaign>;
  listCampaigns(): Promise<Campaign[]>;
  matchCreators(campaignId: string): Promise<MatchResult>;
  listNegotiations(): Promise<Negotiation[]>;
  getNegotiation(id: string): Promise<Negotiation>;
  startNegotiation(campaignId: string, creatorId: string): Promise<Negotiation>;
  sendReply(id: string, text: string, requestId: string): Promise<Negotiation>;
  confirmIntent(id: string, intent: Intent): Promise<Negotiation>;
  recordBrandDecision(id: string, approvedCap: number | null): Promise<Negotiation>;
  approveDraft(id: string, draftId: string, text: string): Promise<Negotiation>;
  rejectDraft(id: string, draftId: string): Promise<Negotiation>;
  /** Streams the draft as plain text. The server checks and saves it when the stream ends. */
  streamDraft(id: string, signal?: AbortSignal | null): Promise<Response>;
  banditAnalytics(): Promise<BanditAnalytics | null>;
  evaluation(): Promise<EvaluationReport | null>;
}

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "");

const SESSION_KEY = "creatordeal-session";
let sessionId: string | null = null;

/** A random id that keeps this visitor's deals separate. It is not a login. */
function getSessionId(): string {
  if (sessionId) return sessionId;
  try {
    sessionId = localStorage.getItem(SESSION_KEY);
    if (!sessionId) localStorage.setItem(SESSION_KEY, (sessionId = crypto.randomUUID()));
  } catch {
    sessionId ??= crypto.randomUUID(); // storage is blocked, so keep it for this visit only
  }
  return sessionId;
}

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        "X-Session-Id": getSessionId(),
        ...init?.headers,
      },
    });
  } catch {
    throw new Error("Can't reach the server. It may be waking up, so try again in a minute.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new Error(detail ?? `The server returned an error (${response.status}).`);
  }
  return response;
}

const get = async <T>(path: string): Promise<T> => (await request(path)).json();
const post = async <T>(path: string, body: unknown = {}): Promise<T> =>
  (await request(path, { method: "POST", body: JSON.stringify(body) })).json();

const httpApi: Api = {
  parseOffer: (text) => post("/campaigns/parse", { text }),
  createCampaign: (input) => post("/campaigns", input),
  listCampaigns: () => get("/campaigns"),
  matchCreators: (campaign_id) => post("/creators/match", { campaign_id }),
  listNegotiations: () => get("/negotiations"),
  getNegotiation: (id) => get(`/negotiations/${id}`),
  startNegotiation: (campaign_id, creator_id) =>
    post("/negotiations/start", { campaign_id, creator_id }),
  sendReply: (id, text, request_id) => post(`/negotiations/${id}/message`, { text, request_id }),
  confirmIntent: (id, intent) => post(`/negotiations/${id}/intent`, { intent }),
  recordBrandDecision: (id, approved_cap) =>
    post(`/negotiations/${id}/brand-decision`, { approved_cap }),
  approveDraft: (id, draft_id, text) => post(`/negotiations/${id}/approve`, { draft_id, text }),
  rejectDraft: (id, draft_id) => post(`/negotiations/${id}/reject`, { draft_id }),
  streamDraft: (id, signal) => request(`/negotiations/${id}/draft`, { method: "POST", signal }),
  banditAnalytics: () => get("/analytics/bandit"),
  evaluation: () => get("/analytics/evaluation"),
};

/** Without a backend URL the app runs on sample data kept in this browser. */
export const usingSampleData = !BASE;
export const api: Api = usingSampleData ? sampleApi : httpApi;
