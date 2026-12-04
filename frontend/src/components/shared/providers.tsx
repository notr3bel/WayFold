"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";
import { useUiStore } from "@/stores/ui-store";

export function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            gcTime: 5 * 60_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  const reducedMotion = useUiStore((s) => s.preferences.reducedMotion);
  const hydratePreferences = useUiStore((s) => s.hydratePreferences);
  const syncSystemTheme = useUiStore((s) => s.syncSystemTheme);

  useEffect(() => {
    hydratePreferences();
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const handleChange = (e: MediaQueryListEvent) => {
      syncSystemTheme(e.matches);
    };
    media.addEventListener("change", handleChange);
    return () => media.removeEventListener("change", handleChange);
  }, [hydratePreferences, syncSystemTheme]);

  const lastUserIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!isSupabaseConfigured()) return;
    const supabase = createClient();
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      const nextUserId = session?.user?.id ?? null;
      const userChanged =
        lastUserIdRef.current !== null && nextUserId !== null && lastUserIdRef.current !== nextUserId;
      if (event === "SIGNED_OUT" || event === "USER_UPDATED" || userChanged) {
        void queryClient.cancelQueries();
        queryClient.clear();
      }
      lastUserIdRef.current = nextUserId;
    });
    return () => subscription.unsubscribe();
  }, [queryClient]);

  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion={reducedMotion === "reduce" ? "always" : "user"}>
        {children}
      </MotionConfig>
    </QueryClientProvider>
  );
}
