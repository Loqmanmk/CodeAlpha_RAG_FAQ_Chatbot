import {
  keepPreviousData,
  type QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useState } from "react";

import {
  createFaq,
  deleteFaq,
  type FaqFilters,
  getFeedbackSummary,
  getSession,
  listFaqs,
  login,
  logout,
  updateFaq,
} from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import type { FaqInput } from "../../api/schemas.ts";

const SESSION_KEY = ["admin", "session"] as const;
const FAQS_KEY = ["faqs"] as const;
const SESSION_STALE_MS = 60_000;

/** A write failed because the session expired: forget it so the guard redirects to sign-in. */
function forgetSessionIfExpired(client: QueryClient, error: unknown): void {
  if (error instanceof ApiError && error.kind === "unauthorized") {
    client.setQueryData(SESSION_KEY, null);
  }
}

/** The signed-in admin (null when signed out). The cookie itself is never readable. */
export function useSession() {
  return useQuery({
    queryKey: SESSION_KEY,
    queryFn: ({ signal }) => getSession({ signal }),
    staleTime: SESSION_STALE_MS,
  });
}

export function useLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ username, password }: { username: string; password: string }) =>
      login(username, password),
    onSuccess: () => client.invalidateQueries({ queryKey: SESSION_KEY }),
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: logout,
    onSettled: () => {
      client.setQueryData(SESSION_KEY, null);
    },
  });
}

export function useFaqs(filters: FaqFilters) {
  return useQuery({
    queryKey: [...FAQS_KEY, filters],
    queryFn: ({ signal }) => listFaqs(filters, { signal }),
    placeholderData: keepPreviousData, // keep the list on screen while a search refines it
  });
}

/** Create (no id) or update (with id); refreshes every FAQ list afterwards. */
export function useSaveFaq() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id?: number; input: FaqInput }) =>
      id === undefined ? createFaq(input) : updateFaq(id, input),
    onSuccess: () => client.invalidateQueries({ queryKey: FAQS_KEY }),
    onError: (error) => {
      forgetSessionIfExpired(client, error);
    },
  });
}

export function useDeleteFaq() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => deleteFaq(id),
    onSuccess: () => client.invalidateQueries({ queryKey: FAQS_KEY }),
    onError: (error) => {
      forgetSessionIfExpired(client, error);
    },
  });
}

/** ``value`` once it has stopped changing for ``delayMs`` (search-as-you-type). */
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setSettled(value);
    }, delayMs);
    return () => {
      window.clearTimeout(timer);
    };
  }, [value, delayMs]);
  return settled;
}

/** Admin: how helpful answers are (loaded with the admin page). */
export function useFeedbackSummary() {
  return useQuery({
    queryKey: ["feedback", "summary"],
    queryFn: ({ signal }) => getFeedbackSummary({ signal }),
  });
}
