import type { Loan } from "./generated";

export interface User {
  id: number;
  name: string;
  enabled?: boolean;
  favorites: number[];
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
  history_nbloans?: number;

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
