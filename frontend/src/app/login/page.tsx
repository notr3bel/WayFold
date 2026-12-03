import { Suspense } from "react";
import { LoginForm } from "@/features/auth/login-form";

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[var(--wf-bg)] text-sm text-[var(--wf-text-muted)]">
          Loading authentication...
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
