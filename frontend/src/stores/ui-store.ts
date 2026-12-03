import { create } from "zustand";

import {
  DEFAULT_PREFERENCES,
  applyPreferencesToDocument,
  clearPreferencesStorage,
  getSystemPrefersDark,
  loadPreferences,
  savePreferences,
  type AppearancePreferences,
  type DensityMode,
  type MotionPreference,
  type ResolvedTheme,
  type ThemeMode,
} from "@/lib/preferences";

interface UiState {
  mobileNavOpen: boolean;
  sidebarCollapsed: boolean;
  dateRangeDays: 7 | 30 | 90;
  preferences: AppearancePreferences;
  resolvedTheme: ResolvedTheme;
  setMobileNavOpen: (open: boolean) => void;
  toggleSidebar: () => void;
  setDateRangeDays: (days: 7 | 30 | 90) => void;
  hydratePreferences: () => void;
  setTheme: (theme: ThemeMode) => void;
  setDensity: (density: DensityMode) => void;
  setReducedMotion: (reducedMotion: MotionPreference) => void;
  syncSystemTheme: (systemPrefersDark: boolean) => void;
  resetPreferences: () => void;
}

export const useUiStore = create<UiState>((set, get) => ({
  mobileNavOpen: false,
  sidebarCollapsed: false,
  dateRangeDays: 30,
  preferences: { ...DEFAULT_PREFERENCES },
  resolvedTheme: "light",
  setMobileNavOpen: (open) => set({ mobileNavOpen: open }),
  toggleSidebar: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setDateRangeDays: (days) => set({ dateRangeDays: days }),

  hydratePreferences: () => {
    const prefs = loadPreferences();
    const resolved = applyPreferencesToDocument(prefs, getSystemPrefersDark());
    set({ preferences: prefs, resolvedTheme: resolved });
  },

  setTheme: (theme) => {
    const next: AppearancePreferences = { ...get().preferences, theme };
    savePreferences(next);
    const resolved = applyPreferencesToDocument(next, getSystemPrefersDark());
    set({ preferences: next, resolvedTheme: resolved });
  },

  setDensity: (density) => {
    const next: AppearancePreferences = { ...get().preferences, density };
    savePreferences(next);
    const resolved = applyPreferencesToDocument(next, getSystemPrefersDark());
    set({ preferences: next, resolvedTheme: resolved });
  },

  setReducedMotion: (reducedMotion) => {
    const next: AppearancePreferences = { ...get().preferences, reducedMotion };
    savePreferences(next);
    const resolved = applyPreferencesToDocument(next, getSystemPrefersDark());
    set({ preferences: next, resolvedTheme: resolved });
  },

  syncSystemTheme: (systemPrefersDark) => {
    const prefs = get().preferences;
    if (prefs.theme !== "system") return;
    const resolved = applyPreferencesToDocument(prefs, systemPrefersDark);
    set({ resolvedTheme: resolved });
  },

  resetPreferences: () => {
    clearPreferencesStorage();
    const defaults = { ...DEFAULT_PREFERENCES };
    const resolved = applyPreferencesToDocument(defaults, getSystemPrefersDark());
    set({ preferences: defaults, resolvedTheme: resolved });
  },
}));
