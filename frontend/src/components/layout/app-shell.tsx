"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowLeftRight,
  Bell,
  Building2,
  ChevronRight,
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
import { useEffect, useState, type ReactNode } from "react";

import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import { Button } from "@/components/ui/button";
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
      { label: "Overview", href: "/", icon: LayoutDashboard },
      { label: "Transactions", href: "/transactions", icon: ArrowLeftRight },
      { label: "Customers", href: "/customers", icon: Users },
      { label: "Products", href: "/products", icon: Package },
      { label: "Reports", href: "/reports", icon: FileBarChart2 },
    ],
  },
  {
    title: "INTELLIGENCE",
    items: [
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
  "/": "Overview",
  "/transactions": "Transactions",
  "/customers": "Customers",
  "/products": "Products",
  "/reports": "Reports",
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
  });

  const { data: alerts } = useQuery({
    queryKey: ["dashboard", "alerts", dateRangeDays],
    queryFn: () => workspaceApi.getOperationalAlerts(dateRangeDays),
  });

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileNavOpen(false);
        setNotifOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [setMobileNavOpen]);

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    queryClient.clear();
    router.push("/login");
    router.refresh();
  }

  const pageTitle =
    ROUTE_TITLES[pathname] ??
    (pathname.startsWith("/workflows/") ? "Adaptive Workspace" : "Overview");

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white">
      <div>
        <div className="flex h-14 items-center justify-between border-b border-[#DDE2DC] px-4">
          <Link href="/" className="focus-visible:rounded-[6px]">
            <WayfoldLogo />
          </Link>
          <button
            type="button"
            className="rounded-[6px] p-1 text-[#65736F] hover:bg-[#F5F4EF] lg:hidden"
            onClick={() => setMobileNavOpen(false)}
            aria-label="Close navigation menu"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Primary navigation" className="space-y-5 px-3 py-4">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title}>
              <p className="px-2.5 text-[11px] font-semibold tracking-wider text-[#65736F]">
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
                            ? "bg-[#E6EFED] text-[#173E43]"
                            : "text-[#243337] hover:bg-[#F5F4EF]"
                        )}
                      >
                        <Icon
                          className={cn(
                            "h-4 w-4 shrink-0",
                            active ? "text-[#173E43]" : "text-[#65736F]"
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

      <div className="border-t border-[#DDE2DC] p-3">
        <div className="rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF] px-3 py-2.5">
          <div className="flex items-center gap-2 text-xs font-medium text-[#243337]">
            <Building2 className="h-3.5 w-3.5 text-[#173E43]" aria-hidden="true" />
            <span className="truncate">
              {userContext?.organization.name ?? "Organization"}
            </span>
          </div>
          <div className="mt-1 flex items-center justify-between text-[11px] text-[#65736F]">
            <span>Role</span>
            <span className="font-mono font-medium text-[#173E43]">
              {userContext?.role ?? "—"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F5F4EF]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-[#DDE2DC] bg-white lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#243337]/40"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-[#DDE2DC] bg-white">
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-4 border-b border-[#DDE2DC] bg-white px-4 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="rounded-[6px] border border-[#DDE2DC] p-1.5 text-[#243337] hover:bg-[#F5F4EF] lg:hidden"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>

            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-sm">
              <Link
                href="/"
                className="hidden text-[#65736F] hover:text-[#173E43] sm:inline"
              >
                Wayfold
              </Link>
              <ChevronRight
                className="hidden h-3.5 w-3.5 text-[#65736F] sm:inline"
                aria-hidden="true"
              />
              {pathname.startsWith("/workflows/") ? (
                <>
                  <Link
                    href="/workflows"
                    className="hidden text-[#65736F] hover:text-[#173E43] sm:inline"
                  >
                    Workflows
                  </Link>
                  <ChevronRight
                    className="hidden h-3.5 w-3.5 text-[#65736F] sm:inline"
                    aria-hidden="true"
                  />
                </>
              ) : null}
              <span className="truncate font-heading font-semibold text-[#243337]">
                {pageTitle}
              </span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((prev) => !prev)}
                aria-label="Operational notifications"
                aria-expanded={notifOpen}
                className="relative flex h-9 w-9 items-center justify-center rounded-[8px] border border-[#DDE2DC] bg-white text-[#243337] hover:bg-[#F5F4EF]"
              >
                <Bell className="h-4 w-4" />
                {alerts && alerts.length > 0 ? (
                  <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[#C36C48]" />
                ) : null}
              </button>

              {notifOpen ? (
                <div className="absolute right-0 mt-2 w-80 rounded-[10px] border border-[#DDE2DC] bg-white p-3 shadow-sm">
                  <div className="flex items-center justify-between border-b border-[#DDE2DC] pb-2">
                    <span className="font-heading text-xs font-semibold text-[#243337]">
                      Operational Alerts
                    </span>
                    <span className="font-mono text-[11px] text-[#65736F]">
                      {alerts?.length ?? 0} active
                    </span>
                  </div>
                  <div className="mt-2 max-h-60 space-y-2 overflow-y-auto">
                    {alerts && alerts.length > 0 ? (
                      alerts.map((alert) => (
                        <div
                          key={alert.id}
                          className="rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF] p-2.5 text-xs"
                        >
                          <div className="flex items-center gap-1.5 font-semibold text-[#243337]">
                            <Activity className="h-3.5 w-3.5 text-[#C36C48]" />
                            <span>{alert.title}</span>
                          </div>
                          <p className="mt-1 text-[#65736F]">{alert.description}</p>
                        </div>
                      ))
                    ) : (
                      <p className="py-3 text-center text-xs text-[#65736F]">
                        No active gateway alerts.
                      </p>
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            {/* Account Summary & Sign Out */}
            <div className="hidden items-center gap-2 rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF] px-2.5 py-1 sm:flex">
              <div className="text-right leading-tight">
                <p className="text-xs font-medium text-[#243337]">
                  {userContext?.full_name ?? userContext?.email ?? "Authenticated User"}
                </p>
                <p className="font-mono text-[10px] text-[#65736F]">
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
