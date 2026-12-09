/**
 * Categorical domain palette: the dataviz reference instance (validated with validate_palette.js; adjacent CVD
 * ΔE >= 10 in both modes). Hues are stepped separately for light and dark surfaces. Fixed order by domain id
 * (D1..D7): colour follows the entity, never its rank. Requirement topics use a neutral grey.
 */
export const DOMAIN_HEX = {
  light: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
  dark: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
} as const;
export const REQUIREMENT_HEX = { light: "#8a8f99", dark: "#6b7280" } as const;

function domainSlot(domainId: string | undefined) {
  const n = Number(String(domainId ?? "").replace(/\D/g, ""));
  return (Number.isFinite(n) && n > 0 ? n - 1 : 0) % 8;
}
/** CSS colour (theme-aware via custom properties) for DOM/SVG use. */
export function domainColor(domainId: string | undefined, isRequirementDomain = false) {
  return isRequirementDomain ? "var(--d-req)" : `var(--d${domainSlot(domainId) + 1})`;
}
/** Resolved hex for canvas renderers (ECharts). */
export function domainHex(domainId: string | undefined, theme: "light" | "dark", isRequirementDomain = false) {
  return isRequirementDomain ? REQUIREMENT_HEX[theme] : DOMAIN_HEX[theme][domainSlot(domainId)]!;
}

export const ENTITY = {
  skill: "var(--skill)",
  task: "var(--task)",
  initiative: "var(--initiative)",
  semantic: "var(--semantic)",
  verified: "var(--verified)",
  partial: "var(--partial)",
  out: "var(--out)",
  unavailable: "var(--unavailable)",
} as const;

/** Resolved hex values for canvas renderers (ECharts) that cannot read CSS variables. */
export const THEME_HEX = {
  dark: {
    text: "#eef0f8", text2: "#c7ccdc", muted: "#959db3", faint: "#646c84", border: "#232944", grid: "#151a2c",
    surface: "#0a0e1c", surface2: "#11162a", skill: "#8b93ff", task: "#2dd4bf", initiative: "#b794f6",
    semantic: "#22d3ee", verified: "#34d399", partial: "#fbbf24", out: "#f2777a", unavailable: "#6b7280", accent: "#7c83ff",
  },
  light: {
    text: "#0b1020", text2: "#353d54", muted: "#545d75", faint: "#8790a3", border: "#e0e3ee", grid: "#eceef5",
    surface: "#f7f8fc", surface2: "#ffffff", skill: "#4f46e5", task: "#0f766e", initiative: "#6d28d9",
    semantic: "#0e7490", verified: "#047857", partial: "#b45309", out: "#c2410c", unavailable: "#6b7280", accent: "#4f46e5",
  },
} as const;
export type ThemeHex = (typeof THEME_HEX)["dark"] | (typeof THEME_HEX)["light"];
