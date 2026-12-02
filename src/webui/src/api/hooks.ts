import useSWR from "swr";
import useSWRImmutable from "swr/immutable";
import { fetcher, SERVER_URL } from "./calls";
import type { BigItem, Loan, UserPreferences } from "./generated";
import type {
  APILoanWithUser,
  Info,
  ItemListEntry,
  ItemModel,
  LedgerEntry,
  Stats,
  User,
} from "./models";

export function useInfo() {
  const { data, error, isLoading } = useSWR<Info>(`${SERVER_URL}/info`, fetcher, {
    refreshInterval: 3600000,
  });

  return {
    info: data,
    isLoading,
    error,
  };
}

export function useStats() {
  const { data, error, isLoading } = useSWRImmutable<Stats>(`${SERVER_URL}/stats`, fetcher);

  return {
    stats: data,
    isLoading,
    error,
  };
}

export function useItem(id?: number | undefined) {
  const url = `${SERVER_URL}/items/${id || 0}`;

  const { data, error, isLoading, mutate } = useSWR<ItemModel>(url, fetcher, {
    dedupingInterval: 30000,
  });

  return {
    item: data,
    isLoading,
    error,
    mutate,
  };
}

interface useItemsProps {
  q?: string;
  sort?: string;
  nb?: number;
}

export function useItems(props?: useItemsProps) {
  let qs = "?";
  if (props?.q) qs += `q=${props.q}&`;
  if (props?.sort) qs += `sort=${props.sort}&`;
  if (props?.nb) qs += `nb=${props.nb}&`;

  const { data, error, isLoading, mutate } = useSWR<ItemListEntry[]>(
    `${SERVER_URL}/items${qs}`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    items: new Map(data ? data.map((i) => [i.id, i]) : null),
    isLoading,
    error,
    mutate,
  };
}

interface useItemsLastseenProps {
  days?: number;
}

export interface ItemLastseenEntry {
  id: number;
  age: number;
  lastseen: string;
}

export function useItemsLastseen(props?: useItemsLastseenProps) {
  let qs = "?";
  if (props?.days) qs += `days=${props.days}`;

  const { data, error, isLoading, mutate } = useSWR<ItemLastseenEntry[]>(
    `${SERVER_URL}/items/lastseen${qs}`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    items: data,
    isLoading,
    error,
    mutate,
  };
}

interface ItemLessLoanedEntry extends ItemModel {
  id: number;
  lastseen: string;
}

export function useItemsLessLoaned() {
  const { data, error, isLoading, mutate } = useSWR<ItemLessLoanedEntry[]>(
    `${SERVER_URL}/items/nbloans`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    items: data,
    isLoading,
    error,
    mutate,
  };
}

// Big Item

export function useBigItem(id?: number | undefined) {
  const url = `${SERVER_URL}/bigitems/${id || 0}`;

  const { data, error, isLoading, mutate } = useSWR<BigItem>(url, fetcher, {
    dedupingInterval: 30000,
  });

  return {
    item: data,
    isLoading,
    error,
    mutate,
  };
}

interface useBigItemsProps {
  q?: string;
  nb?: number;
}

export function useBigItems(props?: useBigItemsProps) {
  let qs = "?";
  if (props?.q) qs += `q=${props.q}&`;
  if (props?.nb) qs += `nb=${props.nb}&`;

  const { data, error, isLoading, mutate } = useSWR<BigItem[]>(
    `${SERVER_URL}/bigitems${qs}`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    items: new Map(data ? data.map((i) => [i.id, i]) : null),
    isLoading,
    error,
    mutate,
  };
}

interface Category {
  id: number;
  name: string;
}

export function useCategories() {
  const { data, error, isLoading } = useSWRImmutable<Category[]>(
    `${SERVER_URL}/categories`,
    fetcher,
  );

  return {
    categories: data && new Map(data.map((i) => [i.id, i.name])),
    isLoading,
    error,
  };
}

export function useUser(id?: number) {
  const url = `${SERVER_URL}/users/${id || 0}`;

  const { data, error, isLoading, mutate } = useSWR<User>(url, fetcher, {
    revalidateOnFocus: false,
    dedupingInterval: 60000,
  });

  return {
    user: data,
    isLoading,
    error,
    mutate,
  };
}

export function useUserHistory(id?: number) {
  const { data, error, isLoading, mutate } = useSWR<Loan[]>(
    `${SERVER_URL}/users/${id}/history`,
    fetcher,
    {
      revalidateOnFocus: false,
      dedupingInterval: 60000,
    },
  );

  return {
    history: data,
    isLoading,
    error,
    mutate,
  };
}

export function useUsers() {
  const { data, error, isLoading, mutate } = useSWR<User[]>(`${SERVER_URL}/users`, fetcher, {
    dedupingInterval: 60000,
  });

  return {
    users: data && new Map(data.map((i) => [i.id, i])),
    isLoading,
    error,
    mutate,
  };
}

export function useLoansLate(minweeks = 0) {
  const { data, error, isLoading } = useSWR<APILoanWithUser[]>(
    `${SERVER_URL}/loans/late?mindays=${minweeks * 7}`,
    fetcher,
    { revalidateOnFocus: false },
  );

  return {
    loans: data,
    isLoading,
    error,
  };
}

export function useLoans() {
  const { data, error, isLoading } = useSWR<APILoanWithUser[]>(`${SERVER_URL}/loans`, fetcher, {
    revalidateOnFocus: false,
  });

  return {
    loans: data,
    isLoading,
    error,
  };
}

export function useLoan(id: number) {
  const { data, error, isLoading, mutate } = useSWR<APILoanWithUser>(
    `${SERVER_URL}/loans/${id}`,
    fetcher,
    {
      revalidateOnFocus: false,
    },
  );

  return {
    loan: data,
    isLoading,
    error,
    mutate,
  };
}

export function useLedger() {
  const { data, error, isLoading } = useSWR<LedgerEntry[]>(`${SERVER_URL}/ledger`, fetcher, {
    revalidateOnFocus: false,
  });

  return {
    ledger: data,
    isLoading,
    error,
  };
}

export function useConfig() {
  const { data, error, isLoading, mutate } = useSWR<Record<string, unknown>>(
    `${SERVER_URL}/config`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    config: data,
    isLoading,
    error,
    mutate,
  };
}

export function usePreferences() {
  const { data, error, isLoading, mutate } = useSWR<UserPreferences>(
    `${SERVER_URL}/users/me/preferences`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    preferences: data,
    isLoading,
    error,
    mutate,
  };
}
