import { QueryClient } from "@tanstack/react-query";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      // A chat message is retried only when the user clicks "Try again", never silently.
      mutations: { retry: false },
      queries: { retry: 1, refetchOnWindowFocus: false },
    },
  });
}
