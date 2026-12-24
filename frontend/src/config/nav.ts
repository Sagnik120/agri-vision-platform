import {
  BellRing, Beef, HandCoins, History, Landmark, LayoutDashboard, LayoutGrid, Leaf, MessagesSquare, PawPrint, ScanLine, Settings, Sprout, Tractor,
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
  /** Hidden from the desktop sidebar (mobile-only hub links). */
  mobileOnly?: boolean;
}

/**
 * Single source of truth for app navigation, in the order a farmer meets things:
 * home and the assistant first, then health checks, then the crop season
 * (plan → schemes → grow → sell), animals, and finally records.
 */
export const APP_NAV: NavItem[] = [
  { href: "/dashboard", label: "nav.dashboard", icon: LayoutDashboard, mobile: true },
  { href: "/saathi", label: "nav.saathi", icon: MessagesSquare, mobile: true },
  { href: "/check/crop", label: "nav.checkCrop", icon: Leaf, group: "nav.gCheck" },
  { href: "/check/animal", label: "nav.checkAnimal", icon: PawPrint },
  { href: "/diagnose", label: "nav.check", icon: ScanLine, primary: true, mobile: true, mobileOnly: true },
  { href: "/plan", label: "nav.plan", icon: Tractor, group: "nav.gCrops" },
  { href: "/schemes", label: "nav.schemes", icon: Landmark },
  { href: "/grow", label: "nav.grow", icon: Sprout },
  { href: "/sell", label: "nav.sell", icon: HandCoins },
  { href: "/livestock", label: "nav.livestock", icon: Beef, group: "nav.gAnimals" },
  { href: "/alerts", label: "nav.alerts", icon: BellRing, group: "nav.gRecords" },
  { href: "/history", label: "nav.history", icon: History },
  { href: "/farm", label: "nav.farm", icon: LayoutGrid, mobile: true, mobileOnly: true },
  { href: "/settings", label: "nav.settings", icon: Settings, mobile: true },
];

/** Tiles on the "My farm" hub (mobile), in the same order as the sidebar. */
export const FARM_HUB: { href: string; label: MessageKey; body: MessageKey; icon: LucideIcon }[] = [
  { href: "/check/crop", label: "nav.checkCrop", body: "farm.checkCrop.body", icon: Leaf },
  { href: "/check/animal", label: "nav.checkAnimal", body: "farm.checkAnimal.body", icon: PawPrint },
  { href: "/plan", label: "nav.plan", body: "farm.plan.body", icon: Tractor },
  { href: "/schemes", label: "nav.schemes", body: "farm.schemes.body", icon: Landmark },
  { href: "/grow", label: "nav.grow", body: "farm.grow.body", icon: Sprout },
  { href: "/sell", label: "nav.sell", body: "farm.sell.body", icon: HandCoins },
  { href: "/livestock", label: "nav.livestock", body: "farm.livestock.body", icon: Beef },
  { href: "/alerts", label: "nav.alerts", body: "alerts.subtitle", icon: BellRing },
  { href: "/history", label: "nav.history", body: "nav.history", icon: History },
];
