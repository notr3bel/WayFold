"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  BrainCircuit,
  Building2,
  ChevronRight,
  Command,
  FileBarChart2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Settings,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { ThemeSwitcher } from "@/components/shared/theme-switcher";
import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import { Button } from "@/components/ui/button";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { createClient } from "@/lib/supabase/client";
import { cn } from "@/lib/utils";
import { workspaceApi } from "@/services/workspace";
import { useUiStore } from "@/stores/ui-store";

interface NavItem {
  label: string;
  href: string;
  icon: typeof LayoutDashboard;
}

const NAV_SECTIONS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "WORKSPACE",
    items: [
      { label: "Intent Canvas", href: "/intent", icon: Command },
      { label: "Overview", href: "/overview", icon: LayoutDashboard },
      { label: "Transactions", href: "/transactions", icon: ArrowLeftRight },
      { label: "Customers", href: "/customers", icon: Users },
      { label: "Products", href: "/products", icon: Package },
      { label: "Reports", href: "/reports", icon: FileBarChart2 },
    ],
  },
  {
    title: "INTELLIGENCE",
    items: [
      { label: "Intelligence Studio", href: "/intelligence", icon: BrainCircuit },
      { label: "Impact Lab", href: "/impact-lab", icon: BarChart3 },
      { label: "Workflows", href: "/workflows", icon: GitBranch },
      { label: "Audit Trail", href: "/audit-trail", icon: ShieldCheck },
    ],
  },
  {
    title: "SYSTEM",
    items: [{ label: "Settings", href: "/settings", icon: Settings }],
  },
];

const ROUTE_TITLES: Record<string, string> = {
  "/intent": "Intent Canvas",
  "/overview": "Overview",
  "/transactions": "Transactions",
  "/customers": "Customers",
  "/products": "Products",
  "/reports": "Reports",
  "/intelligence": "Intelligence Studio",
  "/impact-lab": "Impact Lab",
  "/workflows": "Workflows",
  "/audit-trail": "Audit Trail",
  "/settings": "Settings",
};

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { mobileNavOpen, setMobileNavOpen, dateRangeDays } = useUiStore();
  const [notifOpen, setNotifOpen] = useState(false);

  const { data: userContext } = useQuery({
    queryKey: ["auth", "me"],
    queryFn: workspaceApi.getMe,
    staleTime: QUERY_STALE_TIMES.authMe,
  });

  const { data: alerts } = useQuery({
    queryKey: ["dashboard", "alerts", dateRangeDays],
    queryFn: () => workspaceApi.getOperationalAlerts(dateRangeDays),
    staleTime: QUERY_STALE_TIMES.dashboardAlerts,
  });

  const lastScopeRef = useRef<{ orgId: string; role: string } | null>(null);
  const shellRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!userContext) return;
    const prev = lastScopeRef.current;
    if (
      prev &&
      (prev.orgId !== userContext.organization.id || prev.role !== userContext.role)
    ) {
      void queryClient.cancelQueries();
      queryClient.removeQueries({
        predicate: (q) => q.queryKey[0] !== "auth",
      });
    }
    lastScopeRef.current = {
      orgId: userContext.organization.id,
      role: userContext.role,
    };
  }, [queryClient, userContext]);

  useEffect(() => {
    const shellEl = shellRef.current;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileNavOpen(false);
        setNotifOpen(false);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        if (pathname !== "/intent" && !pathname.startsWith("/workflows/")) {
          e.preventDefault();
          router.push("/intent?focus=1");
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    shellEl?.setAttribute("data-shortcuts-ready", "true");
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      shellEl?.removeAttribute("data-shortcuts-ready");
    };
  }, [pathname, router, setMobileNavOpen]);

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    void queryClient.cancelQueries();
    queryClient.clear();
    router.push("/login");
    router.refresh();
  }

  const pageTitle =
    ROUTE_TITLES[pathname] ??
    (pathname.startsWith("/workflows/") ? "Adaptive Workspace" : "Overview");

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[var(--wf-surface)]">
      <div>
        <div className="flex h-14 items-center justify-between border-b border-[var(--wf-border)] px-4">
          <Link href="/intent" className="focus-visible:rounded-[6px]">
            <WayfoldLogo />
          </Link>
          <button
            type="button"
            className="rounded-[6px] p-1 text-[var(--wf-text-muted)] hover:bg-[var(--wf-hover)] lg:hidden"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary navigation" className="space-y-5 px-3 py-4">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title}>
              <p className="px-2.5 text-[11px] font-semibold tracking-wider text-[var(--wf-text-muted)]">
                {section.title}
              </p>
              <ul className="mt-1.5 space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        onClick={() => {
                          setMobileNavOpen(false);
                          setNotifOpen(false);
                        }}
                        aria-current={active ? "page" : undefined}
                        className={cn(
                          "flex items-center gap-2.5 rounded-[8px] px-2.5 py-2 text-sm font-medium transition-colors",
                          active
                            ? "bg-[var(--wf-selected)] text-[var(--wf-primary)]"
                            : "text-[var(--wf-text)] hover:bg-[var(--wf-hover)]"
                        )}
                      >
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0",
                            active ? "text-[var(--wf-primary)]" : "text-[var(--wf-text-muted)]"
                          )}
                          aria-hidden="true"
                        />
                        <span>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      <div className="border-t border-[var(--wf-border)] p-3">
        <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-3 py-2.5">
          <div className="flex items-center gap-2 text-xs font-medium text-[var(--wf-text)]">
            <Building2 className="h-3.5 w-3.5 text-[var(--wf-primary)]" aria-hidden="true" />
            <span className="truncate">
              {userContext?.organization.name ?? "Organization"}
            </span>
          </div>
          <div className="mt-1 flex items-center justify-between text-[11px] text-[var(--wf-text-muted)]">
            <span>Role</span>
            <span className="font-mono font-medium text-[var(--wf-primary)]">
              {userContext?.role ?? "—"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div ref={shellRef} className="flex min-h-screen bg-[var(--wf-bg)] text-[var(--wf-text)]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-[var(--wf-border)] bg-[var(--wf-surface)] lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[var(--wf-overlay)]"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-[var(--wf-border)] bg-[var(--wf-surface)]">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-[var(--wf-border)] bg-[var(--wf-surface)] px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="rounded-[6px] border border-[var(--wf-border)] p-1.5 text-[var(--wf-text)] hover:bg-[var(--wf-hover)] lg:hidden"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-sm">
              <Link
                href="/intent"
                className="hidden text-[var(--wf-text-muted)] hover:text-[var(--wf-primary)] sm:inline"
              >
                Wayfold
              </Link>
              <ChevronRight
                className="hidden h-3.5 w-3.5 text-[var(--wf-text-muted)] sm:inline"
                aria-hidden="true"
              />
              {pathname.startsWith("/workflows/") ? (
                <>
                  <Link
                    href="/workflows"
                    className="hidden text-[var(--wf-text-muted)] hover:text-[var(--wf-primary)] sm:inline"
                  >
                    Workflows
                  </Link>
                  <ChevronRight
                    className="hidden h-3.5 w-3.5 text-[var(--wf-text-muted)] sm:inline"
                    aria-hidden="true"
                  />
                </>
              ) : null}
              <span className="truncate font-heading font-semibold text-[var(--wf-text)]">
                {pageTitle}
              </span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            <ThemeSwitcher />

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((prev) => !prev)}
                aria-label="Operational notifications"
                aria-expanded={notifOpen}
                className="relative flex h-9 w-9 items-center justify-center rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text)] hover:bg-[var(--wf-hover)]"
              >
                <Bell className="h-4 w-4" />
                {alerts && alerts.length > 0 ? (
                  <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[var(--wf-accent)]" />
                ) : null}
              </button>

              {notifOpen ? (
                <div className="absolute right-0 mt-2 w-80 rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface-elevated)] p-3 shadow-sm">
                  <div className="flex items-center justify-between border-b border-[var(--wf-border)] pb-2">
                    <span className="font-heading text-xs font-semibold text-[var(--wf-text)]">
                      Operational Alerts
                    </span>
                    <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                      {alerts?.length ?? 0} active
                    </span>
                  </div>
                  <div className="mt-2 max-h-60 space-y-2 overflow-y-auto">
                    {alerts && alerts.length > 0 ? (
                      alerts.map((alert) => (
                        <div
                          key={alert.id}
                          className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-2.5 text-xs"
                        >
                          <div className="flex items-center gap-1.5 font-semibold text-[var(--wf-text)]">
                            <Activity className="h-3.5 w-3.5 text-[var(--wf-accent)]" />
                            <span>{alert.title}</span>
                          </div>
                          <p className="mt-1 text-[var(--wf-text-muted)]">{alert.description}</p>
                        </div>
                      ))
                    ) : (
                      <p className="py-3 text-center text-xs text-[var(--wf-text-muted)]">
                        No active gateway alerts.
                      </p>
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            {/* Account Summary & Sign Out */}
            <div className="hidden items-center gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2.5 py-1 sm:flex">
              <div className="text-right leading-tight">
                <p className="text-xs font-medium text-[var(--wf-text)]">
                  {userContext?.full_name ?? userContext?.email ?? "Authenticated User"}
                </p>
                <p className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                  {userContext?.organization.name ?? "Workspace"}
                </p>
              </div>
            </div>

            <Button
              variant="secondary"
              size="sm"
              onClick={handleSignOut}
              aria-label="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign out</span>
            </Button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
