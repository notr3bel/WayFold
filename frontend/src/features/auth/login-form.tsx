"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Loader2, Lock } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { createClient, isSupabaseConfigured } from "@/lib/supabase/client";

const loginSchema = z.object({
  email: z.string().email("Enter a valid corporate email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

type LoginValues = z.infer<typeof loginSchema>;

export function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [authError, setAuthError] = useState<string | null>(null);
  const configured = isSupabaseConfigured();

  const expiredNotice =
    searchParams.get("reason") === "session_expired"
      ? "Your session expired. Please sign in again."
      : null;

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  async function onSubmit(values: LoginValues) {
    setAuthError(null);
    if (!configured) {
      setAuthError(
        "Supabase Auth environment variables are not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY in frontend/.env.local."
      );
      return;
    }

    const supabase = createClient();
    const { error } = await supabase.auth.signInWithPassword({
      email: values.email,
      password: values.password,
    });

    if (error) {
      setAuthError(error.message || "Invalid email or password");
      return;
    }

    const redirectTo = searchParams.get("redirectTo") || "/";
    const safeRedirect =
      redirectTo.startsWith("/") &&
      !redirectTo.startsWith("//") &&
      !redirectTo.includes("\\")
        ? redirectTo
        : "/";
    router.push(safeRedirect);
    router.refresh();
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#F5F4EF] px-4 py-12">
      <div className="w-full max-w-[420px]">
        <div className="mb-8 flex flex-col items-center text-center">
          <WayfoldLogo />
          <h1 className="mt-5 font-heading text-2xl font-bold tracking-tight text-[#243337]">
            Sign in to Wayfold
          </h1>
          <p className="mt-1.5 text-sm text-[#65736F]">
            A shorter way to everything. Enterprise Operations Workspace.
          </p>
        </div>

        <Card>
          <CardContent className="p-6">
            {!configured ? (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2.5 rounded-[8px] border border-[#9A681C]/30 bg-[#9A681C]/10 p-3 text-xs text-[#243337]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#9A681C]" />
                <div>
                  <p className="font-semibold">Supabase Configuration Required</p>
                  <p className="mt-0.5 text-[#65736F]">
                    Configure <code className="font-mono">NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
                    <code className="font-mono">NEXT_PUBLIC_SUPABASE_ANON_KEY</code> to enable
                    authentication.
                  </p>
                </div>
              </div>
            ) : null}

            {expiredNotice ? (
              <div
                role="status"
                className="mb-4 rounded-[8px] border border-[#326D91]/30 bg-[#326D91]/10 px-3 py-2 text-xs text-[#326D91]"
              >
                {expiredNotice}
              </div>
            ) : null}

            {authError ? (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2 rounded-[8px] border border-[#B63E3E]/30 bg-[#B63E3E]/10 px-3 py-2.5 text-xs text-[#B63E3E]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{authError}</span>
              </div>
            ) : null}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
              <div>
                <label
                  htmlFor="email"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#65736F]"
                >
                  Work Email
                </label>
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@company.com"
                  aria-invalid={Boolean(errors.email)}
                  {...register("email")}
                />
                {errors.email ? (
                  <p role="alert" className="mt-1 text-xs text-[#B63E3E]">
                    {errors.email.message}
                  </p>
                ) : null}
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-[#65736F]"
                >
                  Password
                </label>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="••••••••"
                  aria-invalid={Boolean(errors.password)}
                  {...register("password")}
                />
                {errors.password ? (
                  <p role="alert" className="mt-1 text-xs text-[#B63E3E]">
                    {errors.password.message}
                  </p>
                ) : null}
              </div>

              <Button
                type="submit"
                variant="primary"
                className="w-full"
                disabled={isSubmitting}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Signing in...
                  </>
                ) : (
                  <>
                    <Lock className="h-4 w-4" />
                    Sign in to Workspace
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        <p className="mt-6 text-center text-xs text-[#65736F]">
          Protected by organization RBAC and Supabase Auth. Public registration is disabled.
        </p>
      </div>
    </div>
  );
}
