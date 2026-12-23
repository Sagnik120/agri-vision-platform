import {
  BellRing, Beef, HandCoins, History, LayoutDashboard, LayoutGrid, MessagesSquare, ScanLine, Settings, Sprout, Tractor,
  type LucideIcon,
} from "lucide-react";

import type { MessageKey } from "@/core/i18n";

export interface NavItem {
  href: string;
  label: MessageKey;
  icon: LucideIcon;
  /** Rendered as the raised centre button in the mobile tab bar. */
  primary?: boolean;
  /** Shown in the 5-slot mobile tab bar (everything else is reachable from "My farm"). */
  mobile?: boolean;
  /** Sidebar group heading shown above this item. */
  group?: MessageKey;
}

/** Single source of truth for app navigation — add new sections here. */
export const APP_NAV: NavItem[] = [
  { href: "/dashboard", label: "nav.dashboard", icon: LayoutDashboard, mobile: true },
  { href: "/saathi", label: "nav.saathi", icon: MessagesSquare, mobile: true },
  { href: "/diagnose", label: "nav.diagnose", icon: ScanLine, primary: true, mobile: true },
  { href: "/plan", label: "nav.plan", icon: Tractor, group: "nav.farm" },
  { href: "/grow", label: "nav.grow", icon: Sprout },
  { href: "/sell", label: "nav.sell", icon: HandCoins },
  { href: "/livestock", label: "nav.livestock", icon: Beef },
  { href: "/alerts", label: "nav.alerts", icon: BellRing },
  { href: "/history", label: "nav.history", icon: History },
  { href: "/farm", label: "nav.farm", icon: LayoutGrid, mobile: true },
  { href: "/settings", label: "nav.settings", icon: Settings, mobile: true },
];

/** Tiles on the "My farm" hub, in farm-cycle order. */
export const FARM_HUB: { href: string; label: MessageKey; body: MessageKey; icon: LucideIcon }[] = [
  { href: "/saathi", label: "nav.saathi", body: "farm.saathi.body", icon: MessagesSquare },
  { href: "/plan", label: "nav.plan", body: "farm.plan.body", icon: Tractor },
  { href: "/grow", label: "nav.grow", body: "farm.grow.body", icon: Sprout },
  { href: "/sell", label: "nav.sell", body: "farm.sell.body", icon: HandCoins },
  { href: "/livestock", label: "nav.livestock", body: "farm.livestock.body", icon: Beef },
  { href: "/alerts", label: "nav.alerts", body: "alerts.subtitle", icon: BellRing },
  { href: "/history", label: "nav.history", body: "nav.history", icon: History },
];
