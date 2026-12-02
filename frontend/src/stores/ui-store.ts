import { create } from "zustand";

interface UiState {
  mobileNavOpen: boolean;
  sidebarCollapsed: boolean;
  dateRangeDays: 7 | 30 | 90;
  setMobileNavOpen: (open: boolean) => void;
  toggleSidebar: () => void;
  setDateRangeDays: (days: 7 | 30 | 90) => void;
}

export const useUiStore = create<UiState>((set) => ({
  mobileNavOpen: false,
  sidebarCollapsed: false,
  dateRangeDays: 30,
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setDateRangeDays: (days) => set({ dateRangeDays: days }),
}));
