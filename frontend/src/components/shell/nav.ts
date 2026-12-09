import { ChartScatter, FileSearch, FlaskConical, House, Network, Presentation, Sparkles, type LucideIcon } from "lucide-react";

export interface NavItem {
  href: string;
  label: string;
  short?: string;
  icon: LucideIcon;
  description: string;
  /** Additional path prefixes that belong to this section (old routes, detail pages). */
  also?: string[];
}

/** The five primary destinations. Everything else is reached contextually from these. */
export const NAV: NavItem[] = [
  { href: "/", label: "Home", icon: House, description: "What the engine does, in one screen." },
  { href: "/planner", label: "Initiative Planner", short: "Planner", icon: Sparkles, description: "Describe an initiative; see the tasks and skills it needs." },
  { href: "/taxonomy", label: "Taxonomy Explorer", short: "Taxonomy", icon: Network, description: "Browse skill and task topics by domain and group." },
  { href: "/insights", label: "Insights", icon: ChartScatter, description: "Semantic map, task–skill relationships and workforce patterns.", also: ["/postings"] },
  { href: "/evaluation", label: "Evaluation", icon: FlaskConical, description: "Research results, methodology and limitations." },
];

/** Secondary destinations: available in search, never in the primary bar. */
export const SECONDARY: NavItem[] = [
  { href: "/postings", label: "Job postings", icon: FileSearch, description: "Read any posting with its extracted skills and duties highlighted." },
  { href: "/present", label: "Guided demo", icon: Presentation, description: "A short, keyboard-driven walkthrough for presenting." },
];

export const NAV_ITEMS = [...NAV, ...SECONDARY];

export function isActive(item: NavItem, pathname: string) {
  if (item.href === "/") return pathname === "/";
  return [item.href, ...(item.also ?? [])].some((h) => pathname === h || pathname.startsWith(`${h}/`));
}

export function navFor(pathname: string) {
  return NAV.find((i) => isActive(i, pathname));
}
