// Generated from Pydantic response models. Do not edit.
// Regenerate with: uv run task api-types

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

export interface Item {
  id: number;
  name: string;
  enabled?: boolean;
  players_min: number;
  players_max: number;
  gametime: number;
  age: number;
  big?: boolean;
  outside?: boolean;
  content?: {
    [k: string]: unknown;
  };
  pictures?: string[] | null;
  notes?: string | null;
  lastseen: string;
  created_at: string;
  categories?: number[] | null;
  links?: ApiItemLink[] | null;
  bases?: number[] | null;
  extensions?: number[] | null;
  is_extension?: boolean;
  rating?: number | null;
  return_date?: string | null;
  loans?: ApiLoan[] | null;
}
export interface ApiItemLink {
  name: string;
  ref: string;
  extra?: {
    [k: string]: unknown;
  };
}
/**
 * Full representation of a loan
 */
export interface ApiLoan {
  id: number;
  /**
   * Emprunteur (Vide si supprimé)
   */
  user: number | null;
  item: number;
  start: string;
  stop: string;
  status: string;
  extended: number;
}

export interface ItemCategory {
  /**
   * ID de la catégorie
   */
  id: number;
  /**
   * Nom de la catégorie
   */
  name: string;
}

export interface ItemLink {
  name: string;
  ref: string;
  extra?: {
    [k: string]: unknown;
  };
}

/**
 * Entrée dans la Feuille de Caisse (Emprunts, Abonnements, etc...)
 */
export interface LedgerEntry {
  /**
   * ID de l'entrée de la Feuille de Caisse
   */
  id: number;
  /**
   * Utilisateur ayant effectué l'action
   */
  operator_id: number | null;
  /**
   * Utilisateur concernée (Vide si supprimé)
   */
  user: number | null;
  /**
   * Emprunt lié (Vide pour les cartes et abonnement)
   */
  loan_id: number | null;
  /**
   * Numéro du jeu (Ou -1 pour abonnement, -2 pour carte, Vide si le jeu a été supprimé)
   */
  item_id: number | null;
  /**
   * Coût de l'action
   */
  cost: number;
  /**
   * Argent réellement échangé
   */
  money: number;
  /**
   * Date de l'action
   */
  day: string;
}

/**
 * Full representation of a loan
 */
export interface Loan {
  id: number;
  /**
   * Emprunteur (Vide si supprimé)
   */
  user: number | null;
  item: number;
  start: string;
  stop: string;
  status: string;
  extended: number;
}

export interface UserHistoryLoan {
  id: number;
  name: string;
  start: string;
  stop: string;
  status: string;
  extended: number;
}

export interface UserMailResult {
  title: string;
  body: string;
  to: string[];
  sent?: boolean;
  error?: string | null;
}

export interface UserPreferences {
  newsletter_optin: boolean;
  email_optin: boolean;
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
