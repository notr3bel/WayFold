import { Suspense } from "react";
import { LoginForm } from "@/features/auth/login-form";

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-[#F5F4EF] text-sm text-[#65736F]">
          Loading authentication...
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
