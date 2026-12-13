import type {
  BigItemNewResponse,
  Item,
  ItemNewResponse,
  ItemShort,
  Loan,
  UserMailResult,
  UserPreferences,
} from "./generated";
import type { Account, ApiError, LoanCreateResult, User } from "./models";
export const SERVER_URL = "/api";

let access_token: string | null = null;

export function setToken(token: string) {
  access_token = token;
}

/* biome-ignore lint/suspicious/noExplicitAny: Can return anything */
export async function fetcher(url: string): Promise<any> {
  let options = {};
  if (access_token) options = { headers: { authorization: `bearer ${access_token}` } };

  const res = await fetch(url, options);

  if (res.status >= 400) throw new Error(await res.text(), { cause: res.status });

  return res.json();
}

function fetchWithToken(url: string, params: object = {}) {
  if (access_token) {
    const { headers = {}, ...rest } = params as { headers?: Record<string, string> };
    params = {
      ...rest,
      headers: { ...headers, authorization: `bearer ${access_token}` },
    };
  }
  return fetch(url, params);
}

// Item
// -------------------

export async function exportItems(): Promise<string> {
  const response = await fetchWithToken(`${SERVER_URL}/items/export`);
  return response.text();
}

export async function searchItem(txt: string, includeLoaned = false): Promise<ItemShort[]> {
  if (!txt) return Promise.resolve([]);
  const response = await fetchWithToken(
    encodeURI(`${SERVER_URL}/items/search?q=${txt}${includeLoaned ? "&include_loaned=true" : ""}`),
  );
  return response.json();
}

export async function fetchItem(itemId: number): Promise<Item> {
  const response = await fetchWithToken(`${SERVER_URL}/items/${itemId}`);
  return response.json();
}

export async function updateItem(itemId: number, obj: object): Promise<BigItemNewResponse> {
  const response = await fetchWithToken(`${SERVER_URL}/items/${itemId}`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function updateBigItem(itemId: number, obj: object): Promise<ItemNewResponse> {
  const response = await fetchWithToken(`${SERVER_URL}/bigitems/${itemId}`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function createItem(obj: object): Promise<Item | ApiError> {
  const response = await fetchWithToken(`${SERVER_URL}/items`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function deleteItem(itemId: number) {
  await fetchWithToken(`${SERVER_URL}/items/${itemId}`, {
    method: "DELETE",
  });
}

// Big Item
// -------------------

export async function exportBigItems(): Promise<string> {
  const response = await fetchWithToken(`${SERVER_URL}/bigitems/export`);
  return response.text();
}

export async function createBigItem(obj: object): Promise<BigItemNewResponse> {
  const response = await fetchWithToken(`${SERVER_URL}/bigitems`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function deleteBigItem(itemId: number) {
  await fetchWithToken(`${SERVER_URL}/bigitems/${itemId}`, {
    method: "DELETE",
  });
}

export async function favItem(itemId: number) {
  await fetchWithToken(`${SERVER_URL}/items/${itemId}/favorites`, {
    method: "POST",
  });
}

export async function unfavItem(itemId: number) {
  await fetchWithToken(`${SERVER_URL}/items/${itemId}/favorites`, {
    method: "DELETE",
  });
}

// Loan
// -------------------

export async function createLoan(
  user: number,
  items: number[],
  simulation: boolean,
): Promise<LoanCreateResult> {
  const response = await fetchWithToken(`${SERVER_URL}/loans`, {
    method: "POST",
    body: JSON.stringify({ user, items, simulation }),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function extendLoan(loanId: number): Promise<Loan> {
  const response = await fetchWithToken(`${SERVER_URL}/loans/${loanId}/extend`, {
    method: "POST",
  });
  return response.json();
}

export async function closeLoan(loanId: number): Promise<Loan> {
  const response = await fetchWithToken(`${SERVER_URL}/loans/${loanId}/close`, {
    method: "POST",
  });
  return response.json();
}

// User
// -------------------

export async function getAccount(): Promise<Account> {
  const response = await fetchWithToken(`${SERVER_URL}/users/me`);
  return response.json();
}

export async function exportUsers(): Promise<string> {
  const response = await fetchWithToken(`${SERVER_URL}/users/export`);
  return response.text();
}

export async function fetchUser(userId: number): Promise<User> {
  const response = await fetchWithToken(`${SERVER_URL}/users/${userId}`);
  return response.json();
}

export async function searchUser(txt: string): Promise<User[]> {
  if (!txt) return Promise.resolve([]);
  const response = await fetchWithToken(encodeURI(`${SERVER_URL}/users/search?q=${txt}`));
  return response.json();
}

export async function createUser(obj: object): Promise<User | ApiError> {
  const response = await fetchWithToken(`${SERVER_URL}/users`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function deleteUser(userId: number) {
  const response = await fetchWithToken(`${SERVER_URL}/users/${userId}`, {
    method: "DELETE",
  });
  return response.json();
}

export async function updateUser(userId: number, obj: object): Promise<User> {
  const response = await fetchWithToken(`${SERVER_URL}/users/${userId}`, {
    method: "POST",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}

export async function emailUser(userId: number, send = false): Promise<UserMailResult> {
  const response = await fetchWithToken(
    `${SERVER_URL}/users/${userId}/email${send ? "?send=1" : ""}`,
    {
      method: "POST",
    },
  );
  return response.json();
}

export async function fetchPreferences(): Promise<UserPreferences> {
  const response = await fetchWithToken(`${SERVER_URL}/users/me/preferences`);
  if (!response.ok) throw new Error(await response.text(), { cause: response.status });
  return response.json();
}

export async function updatePreferences(obj: Partial<UserPreferences>): Promise<UserPreferences> {
  const response = await fetchWithToken(`${SERVER_URL}/users/me/preferences`, {
    method: "PATCH",
    body: JSON.stringify(obj),
    headers: { "Content-Type": "application/json" },
  });
  if (!response.ok) throw new Error(await response.text(), { cause: response.status });
  return response.json();
}

// Config
// -------------------

export async function fetchConfig(): Promise<Record<string, unknown>> {
  const response = await fetchWithToken(`${SERVER_URL}/config`);
  return response.json();
}

export async function updateConfig(entries: Record<string, unknown>) {
  const response = await fetchWithToken(`${SERVER_URL}/config`, {
    method: "POST",
    body: JSON.stringify(entries),
    headers: { "Content-Type": "application/json" },
  });
  return response.json();
}
