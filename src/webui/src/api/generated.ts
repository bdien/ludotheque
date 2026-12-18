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

export interface BigItemNew {
  name?: string | null;
  description?: string | null;
  enabled?: boolean | null;
  players_min?: number | null;
  players_max?: number | null;
  lastseen?: string | null;
  content?: string[] | null;
  pictures?: string[] | null;
  notes?: string | null;
}

export interface BigItemNewResponse {
  id: number;
}

export interface BigLoan {
  id: number;
  user_id?: number | null;
  name: string;
  phone?: string | null;
  items?: number[];
  start: string;
  stop?: string | null;
  start_admin?: number | null;
  stop_admin?: number | null;
  deposit: number;
  cost: number;
  comments?: string | null;
  status: "request" | "out" | "in";
}

/**
 * Incoming request to create/update a big loan
 */
export interface BigLoanNew {
  simulation?: boolean;
  user_id?: number | null;
  name?: string | null;
  phone?: string | null;
  items?: number[] | null;
  start?: string | null;
  stop?: string | null;
  start_admin?: number | null;
  stop_admin?: number | null;
  comments?: string | null;
}

export interface BigLoanStartClose {
  comments?: string | null;
}

export interface Info {
  nbitems: number;
  auth_domain?: string;
  pricing: Pricing;
  pricing_big: PricingBig;
  next_opening: string;
  summer_mode: boolean;
  loan: InfoLoan;
  image_max_dim: number;
  email_minperiod: number;
  email_minlate: number;
  item_new: number;
  planning_url: string | null;
  version: string;
}
export interface Pricing {
  regular: number;
  regular_summer: number;
  card: number;
  card_value: number;
  yearly: number;
}
export interface PricingBig {
  members: number;
  non_members: number;
  deposit_single: number;
  deposit_base: number;
  deposit_per_game: number;
}
export interface InfoLoan {
  maxitems: number;
  weeks: number;
  weeks_summer: number;
  extend_max: number;
}

export interface ItemIDName {
  id: number;
  name: string;
}

export interface ItemShort {
  id: number;
  name: string;
  enabled?: boolean;
  players_min?: number | null;
  players_max?: number | null;
  age?: number;
  status?: "in" | "out";
  bases?: number[] | null;
  created_at: string;
  outside?: boolean;
  lastseen?: string | null;
  loanstop?: string | null;
}

export interface Item {
  id: number;
  name: string;
  enabled?: boolean;
  players_min?: number | null;
  players_max?: number | null;
  age?: number;
  status?: "in" | "out";
  bases?: number[] | null;
  created_at: string;
  outside?: boolean;
  lastseen?: string | null;
  loanstop?: string | null;
  description?: string | null;
  gametime?: number | null;
  content?: string[] | null;
  pictures?: string[] | null;
  notes?: string | null;
  return_date?: string | null;
  categories?: number[] | null;
  links?: ItemLink[] | null;
  extensions?: number[] | null;
  ratings?: {
    [k: string]: number;
  } | null;
  loans?: Loan[] | null;
  free?: boolean | null;
}
export interface ItemLink {
  name: string;
  ref: string;
  extra?: ItemLinkExtra | null;
}
export interface ItemLinkExtra {
  complexity?: number | null;
  rating?: number | null;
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

/**
 * Model for creating/modifying an item
 */
export interface ItemNew {
  name?: string | null;
  description?: string | null;
  gametime?: number | null;
  content?: string[] | null;
  pictures?: string[] | null;
  notes?: string | null;
  categories?: number[] | null;
  links?: ItemLink[] | null;
  bases?: number[] | null;
  free?: boolean | null;
  enabled?: boolean;
  players_min?: number | null;
  players_max?: number | null;
  age?: number | null;
  outside?: boolean | null;
  lastseen?: string | null;
}
export interface ItemLink {
  name: string;
  ref: string;
  extra?: ItemLinkExtra | null;
}
export interface ItemLinkExtra {
  complexity?: number | null;
  rating?: number | null;
}

export interface ItemNewResponse {
  id: number;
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
  extra?: ItemLinkExtra | null;
}
export interface ItemLinkExtra {
  complexity?: number | null;
  rating?: number | null;
}

export interface ItemLastSeenGroup {
  name: string;
  length: number;
  items: number[];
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

export interface User {
  id: number;
  name: string;
  enabled: boolean;
  role: string;
  favorites?: number[] | null;
  emails?: string[];
  phones?: string[];
  credit: number;
  notes?: string | null;
  informations?: string | null;
  subscription?: string | null;
  apikey?: string | null;
  calendar_token?: string | null;
  created_at?: string | null;
  last_warning?: string | null;
  history_nbloans?: number | null;
  loans?: Loan[];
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
  item: number;
  name: string;
  start: string;
  stop: string;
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
