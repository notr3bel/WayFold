export type ThemeMode = "light" | "dark" | "system";
export type ResolvedTheme = "light" | "dark";
export type DensityMode = "comfortable" | "compact";
export type MotionPreference = "system" | "reduce";

export interface AppearancePreferences {
  theme: ThemeMode;
  density: DensityMode;
  reducedMotion: MotionPreference;
}

export const PREFERENCES_STORAGE_KEY = "wayfold:preferences:v1";

export const DEFAULT_PREFERENCES: AppearancePreferences = {
  theme: "light",
  density: "comfortable",
  reducedMotion: "system",
};

const VALID_THEMES = new Set<ThemeMode>(["light", "dark", "system"]);
const VALID_DENSITIES = new Set<DensityMode>(["comfortable", "compact"]);
const VALID_MOTIONS = new Set<MotionPreference>(["system", "reduce"]);

export function sanitizePreferences(raw: unknown): AppearancePreferences {
  if (!raw || typeof raw !== "object") {
    return { ...DEFAULT_PREFERENCES };
  }
  const obj = raw as Record<string, unknown>;
  const theme = VALID_THEMES.has(obj.theme as ThemeMode)
    ? (obj.theme as ThemeMode)
    : DEFAULT_PREFERENCES.theme;
  const density = VALID_DENSITIES.has(obj.density as DensityMode)
    ? (obj.density as DensityMode)
    : DEFAULT_PREFERENCES.density;
  const reducedMotion = VALID_MOTIONS.has(obj.reducedMotion as MotionPreference)
    ? (obj.reducedMotion as MotionPreference)
    : DEFAULT_PREFERENCES.reducedMotion;
  return { theme, density, reducedMotion };
}

export function loadPreferences(): AppearancePreferences {
  if (typeof window === "undefined") {
    return { ...DEFAULT_PREFERENCES };
  }
  try {
    const raw = window.localStorage.getItem(PREFERENCES_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_PREFERENCES };
    return sanitizePreferences(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_PREFERENCES };
  }
}

export function savePreferences(prefs: AppearancePreferences): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage quota / privacy mode errors cleanly
  }
}

export function clearPreferencesStorage(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(PREFERENCES_STORAGE_KEY);
  } catch {
    // Ignore cleanly
  }
}

export function getSystemPrefersDark(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function resolveTheme(theme: ThemeMode, systemPrefersDark: boolean): ResolvedTheme {
  if (theme === "dark") return "dark";
  if (theme === "light") return "light";
  return systemPrefersDark ? "dark" : "light";
}

export function applyPreferencesToDocument(
  prefs: AppearancePreferences,
  systemPrefersDark: boolean
): ResolvedTheme {
  const resolved = resolveTheme(prefs.theme, systemPrefersDark);
  if (typeof document !== "undefined") {
    const root = document.documentElement;
    root.dataset.theme = resolved;
    root.dataset.density = prefs.density;
    root.dataset.reducedMotion = prefs.reducedMotion;
    root.style.colorScheme = resolved;
  }
  return resolved;
}

export const THEME_INIT_SCRIPT = `(function(){try{var r=localStorage.getItem('${PREFERENCES_STORAGE_KEY}');var p=r?JSON.parse(r):{};var t=p.theme==='dark'||p.theme==='light'||p.theme==='system'?p.theme:'light';var d=p.density==='compact'?'compact':'comfortable';var m=p.reducedMotion==='reduce'?'reduce':'system';var dark=t==='dark'||(t==='system'&&window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches);var res=dark?'dark':'light';var el=document.documentElement;el.dataset.theme=res;el.dataset.density=d;el.dataset.reducedMotion=m;el.style.colorScheme=res;}catch(e){}})();`;
