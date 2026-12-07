import type { Loan } from "./generated";

export interface Info {
  nbitems: number;
  domain: string;
  version: string;
  next_opening: string;
  summer_mode: boolean;
  pricing: {
    regular: number;
    regular_summer: number;
    yearly: number;
    card: number;
    card_value: number;
  };
  pricing_big: {
    members: number;
    non_members: number;
    deposit_single: number;
    deposit_base: number;
    deposit_per_game: number;
  };
  loan: {
    maxitems: number;
    weeks: number;
    weeks_summer: number;
    extend_max: number;
  };
  image_max: number;
  email_minperiod: number;
  email_minlate: number;
  item_new: number;
  planning_url: string;
}

export interface User {
  id: number;
  name: string;
  enabled?: boolean;
  role: string;
  emails: string[];
  phones: string[];
  credit: number;
  notes?: string;
  informations?: string;
  subscription?: string;
  apikey?: string;
  calendar_token?: string;
  created_at?: string;
  last_warning?: string;
  loans?: Loan[];

  oldest_loan?: string;
  nbloans?: number;
}

export interface Account {
  id: number;
  role: string;
  rights: string[];
}

export interface LoanCreateResult {
  cost: number;
  items_cost: number[];
  stop_date: string;
  topay: {
    credit: number;
    real: number;
  };
  new_credit: number;
  loans: Loan[];
}

export interface ApiError {
  detail: string;
}

export type Stats = Record<
  string,
  {
    items: {
      totalin: number;
      totalout: number;
      in: number;
      out: number;
    };
    users: {
      month: number;
      day: number;
    };
  }
>;
