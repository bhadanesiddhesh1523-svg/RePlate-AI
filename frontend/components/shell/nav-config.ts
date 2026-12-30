import {
  AlertTriangle,
  Building2,
  CalendarClock,
  ClipboardCheck,
  Clock,
  FileSearch,
  Inbox,
  LayoutList,
  PackageCheck,
  ScrollText,
  Truck,
  UserCheck,
  type LucideIcon,
} from "lucide-react";

export type ShellRole = "donor" | "ngo" | "volunteer" | "admin";

export interface NavItem {
  id: string;
  labelKey: string;
  href: string;
  Icon: LucideIcon;
}

export const ROLE_NAV_ITEMS: Record<ShellRole, NavItem[]> = {
  donor: [
    { id: "dispatch", labelKey: "donor.dispatch", href: "/dashboard?role=donor", Icon: Clock },
    { id: "listings", labelKey: "donor.listings", href: "/dashboard?role=donor&tab=listings", Icon: LayoutList },
    { id: "requests", labelKey: "donor.requests", href: "/dashboard?role=donor&tab=requests", Icon: Inbox },
    { id: "org", labelKey: "donor.profile", href: "/dashboard?role=donor&tab=org", Icon: Building2 },
  ],
  ngo: [
    { id: "browse", labelKey: "ngo.browse", href: "/dashboard?role=ngo", Icon: FileSearch },
    { id: "requests", labelKey: "ngo.requests", href: "/dashboard?role=ngo&tab=requests", Icon: Inbox },
    { id: "deliveries", labelKey: "ngo.deliveries", href: "/dashboard?role=ngo&tab=deliveries", Icon: Truck },
    { id: "org", labelKey: "ngo.profile", href: "/dashboard?role=ngo&tab=org", Icon: Building2 },
  ],
  volunteer: [
    { id: "tasks", labelKey: "volunteer.tasks", href: "/dashboard?role=volunteer", Icon: ClipboardCheck },
    { id: "active", labelKey: "volunteer.deliveries", href: "/dashboard?role=volunteer&tab=active", Icon: PackageCheck },
    { id: "schedule", labelKey: "volunteer.availability", href: "/dashboard?role=volunteer&tab=schedule", Icon: CalendarClock },
    { id: "profile", labelKey: "volunteer.profile", href: "/dashboard?role=volunteer&tab=profile", Icon: UserCheck },
  ],
  admin: [
    { id: "ops", labelKey: "admin.ops", href: "/dashboard?role=admin", Icon: Clock },
    { id: "review", labelKey: "admin.review", href: "/dashboard?role=admin&tab=review", Icon: UserCheck },
    { id: "incidents", labelKey: "admin.incidents", href: "/dashboard?role=admin&tab=incidents", Icon: AlertTriangle },
    { id: "audit", labelKey: "admin.audit", href: "/dashboard?role=admin&tab=audit", Icon: ScrollText },
  ],
};

export function getSurfaceForRole(role: ShellRole): "paper" | "night" {
  return role === "admin" ? "night" : "paper";
}
