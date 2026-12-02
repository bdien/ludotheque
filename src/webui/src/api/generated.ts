// Generated from Pydantic response models. Do not edit.
// Regenerate with: uv run task api-types

export interface UserPreferences {
  newsletter_optin: boolean;
  email_optin: boolean;
}

export interface BigItemResponse {
  id: number;
  name: string;
  description?: string | null;
  enabled?: boolean;
  players_min: number | null;
  players_max: number | null;
  created_at: string;
  lastseen?: string | null;
  loanstop?: string | null;
  content?: string[] | null;
  pictures?: string[] | null;
  status: "out" | "in";
  return_date?: string | null;
  notes?: string | null;
}

export interface BigItem {
  id: number;
  name: string;
  description?: string | null;
  enabled?: boolean;
  players_min: number | null;
  players_max: number | null;
  created_at: string;
  lastseen?: string | null;
  loanstop?: string | null;
  content?: string[] | null;
  pictures?: string[] | null;
  status: "out" | "in";
  return_date?: string | null;
  notes?: string | null;
}

export interface Loan {
  id: number;
  item: number;
  name?: string | null;
  start: string;
  stop: string;
  status?: string | null;
  extended?: number | null;
}

export interface BigLoanResponse {
  id: number;
  user_id?: number | null;
  name: string;
  phone?: string | null;
  items: number[];
  start: string;
  stop?: string | null;
  start_admin?: number | null;
  stop_admin?: number | null;
  deposit: number;
  cost: number;
  subscription_cost?: number;
  comments?: string | null;
  status: "request" | "out" | "in";
}

export interface BigLoanCreation {
  simulation?: boolean;
  user_id?: number | null;
  user_name?: string | null;
  user_phone?: string | null;
  is_association?: boolean | null;
  items: number[];
  start?: string | null;
  stop?: string | null;
  start_admin?: number | null;
  stop_admin?: number | null;
  comments?: string | null;
}

export interface BigLoanStartClose {
  comments?: string | null;
}
