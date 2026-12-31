import type { ShellRole } from "@/components/shell/nav-config";

export interface MeMembership {
  organization_id: string;
  organization_type: string;
  verification_status: string;
  membership_role: string;
}

export interface MePayload {
  id: string;
  email: string;
  display_name: string;
  avatar_url?: string | null;
  preferred_language?: string;
  is_platform_admin: boolean;
  memberships: MeMembership[];
  volunteer_status: string | null;
}

export function sanitizeNextPath(raw?: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed.startsWith("/") || trimmed.startsWith("//") || trimmed.startsWith("/\\")) {
    return null;
  }
  return trimmed;
}

export function getPermittedRoles(user: MePayload): ShellRole[] {
  const roles = new Set<ShellRole>();
  if (user.is_platform_admin) {
    roles.add("admin");
  }
  for (const m of user.memberships) {
    if (m.organization_type === "donor") roles.add("donor");
    if (m.organization_type === "ngo") roles.add("ngo");
  }
  if (user.volunteer_status !== null) {
    roles.add("volunteer");
  }
  return Array.from(roles);
}

export function hasAnyAssignedRole(user: MePayload): boolean {
  return getPermittedRoles(user).length > 0;
}

export function resolveDefaultDashboardPath(user: MePayload): string {
  if (user.is_platform_admin) return "/dashboard?role=admin";
  if (
    user.memberships.some(
      (m) => m.organization_type === "donor" && m.verification_status === "approved"
    )
  ) {
    return "/dashboard?role=donor";
  }
  if (
    user.memberships.some(
      (m) => m.organization_type === "ngo" && m.verification_status === "approved"
    )
  ) {
    return "/dashboard?role=ngo";
  }
  if (user.memberships.some((m) => m.organization_type === "donor")) {
    return "/dashboard?role=donor&tab=org";
  }
  if (user.memberships.some((m) => m.organization_type === "ngo")) {
    return "/dashboard?role=ngo&tab=org";
  }
  if (user.volunteer_status !== null) {
    return "/dashboard?role=volunteer";
  }
  // Newly registered user: land on onboarding tab so they can register an org or volunteer profile
  return "/dashboard?role=donor&tab=org";
}

export function canAccessDashboardRoute(
  user: MePayload,
  role: ShellRole,
  tab?: string
): boolean {
  // Admin dashboard is strictly restricted to platform admins
  if (role === "admin") {
    return user.is_platform_admin;
  }
  if (user.is_platform_admin) {
    return true;
  }
  // Onboarding routes allow signed-in users to register a donor/NGO org or volunteer profile
  if (tab === "org" || tab === "profile") {
    return true;
  }
  const permitted = getPermittedRoles(user);
  if (permitted.includes(role)) {
    return true;
  }
  // Brand-new users (no org/volunteer profile yet) may visit onboarding/role entry routes
  if (permitted.length === 0) {
    return true;
  }
  return false;
}
