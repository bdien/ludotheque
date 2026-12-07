import { create } from "zustand";
import type { Info } from "../api/generated";
import type { Account } from "../api/models";

export interface SnackbarMessage {
  message: string;
  severity: "success" | "error" | "warning" | "info";
}

interface GlobalStore {
  info: Info;
  account: Account;
  snackbar: SnackbarMessage | null;
  setInfo: (info: Info) => void;
  setAccount: (account: Account) => void;
  showSnackbar: (message: string, severity?: SnackbarMessage["severity"]) => void;
  hideSnackbar: () => void;
}

export const useGlobalStore = create<GlobalStore>((set) => ({
  // Server info (Default value to avoid undefined)
  info: {
    nbitems: 0,
    auth_domain: "",
    version: "",
    next_opening: "",
    summer_mode: false,
    pricing: {
      regular: 0,
      regular_summer: 0,
      yearly: 0,
      card: 0,
      card_value: 0,
    },
    pricing_big: {
      members: 0,
      non_members: 0,
      deposit_single: 0,
      deposit_base: 0,
      deposit_per_game: 0,
    },
    loan: {
      maxitems: 0,
      weeks: 0,
      weeks_summer: 0,
      extend_max: 0,
    },
    image_max_dim: 0,
    email_minperiod: 0,
    email_minlate: 0,
    item_new: 0,
    planning_url: "",
  },
  // User account (Default value to avoid undefined)
  account: {
    id: 0,
    role: "",
    rights: [],
  },
  snackbar: null,
  setInfo: (value: Info) => set(() => ({ info: value })),
  setAccount: (value: Account) => set(() => ({ account: value })),
  showSnackbar: (message: string, severity: SnackbarMessage["severity"] = "success") =>
    set(() => ({ snackbar: { message, severity } })),
  hideSnackbar: () => set(() => ({ snackbar: null })),
}));
