import useSWR from "swr";
import useSWRImmutable from "swr/immutable";
import { fetcher, SERVER_URL } from "./calls";
import type {
  BigItem,
  Info,
  Item,
  ItemCategory,
  ItemLastSeenGroup,
  ItemShort,
  LedgerEntry,
  Loan,
  UserHistoryLoan,
  UserPreferences,
} from "./generated";
import type { Stats, User } from "./models";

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
  // No id means a new item: skip the request entirely (SWR key = null).
  const { data, error, isLoading, mutate } = useSWR<Item>(
    id ? `${SERVER_URL}/items/${id}` : null,
    fetcher,
    { dedupingInterval: 30000 },
  );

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

  const { data, error, isLoading, mutate } = useSWR<ItemShort[]>(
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

export function useItemsLastseen(props?: useItemsLastseenProps) {
  let qs = "?";
  if (props?.days) qs += `days=${props.days}`;

  const { data, error, isLoading, mutate } = useSWR<ItemLastSeenGroup[]>(
    `${SERVER_URL}/items/lastseen${qs}`,
    fetcher,
    { dedupingInterval: 60000 },
  );

  return {
    groups: data,
    isLoading,
    error,
    mutate,
  };
}

// Big Item

export function useBigItem(id?: number | undefined) {
  // No id: skip the request entirely (SWR key = null).
  const { data, error, isLoading, mutate } = useSWR<BigItem>(
    id ? `${SERVER_URL}/bigitems/${id}` : null,
    fetcher,
    { dedupingInterval: 30000 },
  );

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

export function useCategories() {
  const { data, error, isLoading } = useSWRImmutable<ItemCategory[]>(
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
  // No id means a new user: skip the request entirely (SWR key = null).
  const { data, error, isLoading, mutate } = useSWR<User>(
    id ? `${SERVER_URL}/users/${id}` : null,
    fetcher,
    {
      revalidateOnFocus: false,
      dedupingInterval: 60000,
    },
  );

  return {
    user: data,
    isLoading,
    error,
    mutate,
  };
}

export function useUserHistory(id?: number) {
  const { data, error, isLoading, mutate } = useSWR<UserHistoryLoan[]>(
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
  const { data, error, isLoading } = useSWR<Loan[]>(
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
  const { data, error, isLoading } = useSWR<Loan[]>(`${SERVER_URL}/loans`, fetcher, {
    revalidateOnFocus: false,
  });

  return {
    loans: data,
    isLoading,
    error,
  };
}

export function useLoan(id: number) {
  const { data, error, isLoading, mutate } = useSWR<Loan>(`${SERVER_URL}/loans/${id}`, fetcher, {
    revalidateOnFocus: false,
  });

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
