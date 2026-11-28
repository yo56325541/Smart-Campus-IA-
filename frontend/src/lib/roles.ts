import type { Institution, Role } from "@/lib/types";

/** Rôles du personnel (espace /admin). Le candidat a son propre espace. */
export const STAFF_ROLES: Role[] = [
  "admin",
  "direction",
  "responsable_academique_iit",
  "responsable_academique_isb",
  "responsable_entretien",
];

export const ALL_ROLES: Role[] = ["candidat", ...STAFF_ROLES];

export const roleLabels: Record<Role, string> = {
  admin: "Administrateur",
  candidat: "Candidat",
  direction: "Direction",
  responsable_academique_iit: "Responsable académique IIT",
  responsable_academique_isb: "Responsable académique ISB",
  responsable_entretien: "Responsable entretien",
};

export function isStaff(role: Role | null | undefined): boolean {
  return Boolean(role && STAFF_ROLES.includes(role));
}

/** Page d'accueil après connexion selon le rôle. */
export function homeForRole(role: Role): string {
  return role === "candidat" ? "/dashboard" : "/admin/dashboard";
}

/** Institution imposée par le rôle (responsables académiques). */
export function roleInstitution(role: Role): Institution | null {
  if (role === "responsable_academique_iit") return "IIT";
  if (role === "responsable_academique_isb") return "ISB";
  return null;
}

/** Permissions UI calquées sur les dépendances FastAPI (app/deps.py et routers). */
export const can = {
  /** GET /dashboard/stats — require_staff */
  viewStats: (role: Role) => isStaff(role),
  /** /admin/users, /admin/roles, sync — require_admin */
  manageUsers: (role: Role) => role === "admin",
  /** GET /applications (staff) — tout le personnel */
  viewApplications: (role: Role) => isStaff(role),
  /** PATCH /applications/{id}/status */
  changeApplicationStatus: (role: Role) =>
    ["admin", "direction", "responsable_academique_iit", "responsable_academique_isb"].includes(role),
  /** PATCH /documents/{id}/verify */
  verifyDocuments: (role: Role) =>
    ["admin", "responsable_academique_iit", "responsable_academique_isb"].includes(role),
  /** POST /applications/{id}/interview(/result) */
  manageInterviews: (role: Role) => role === "admin" || role === "responsable_entretien",
  /** POST/PATCH/DELETE /programs… — require_academic_manager */
  managePrograms: (role: Role) =>
    ["admin", "responsable_academique_iit", "responsable_academique_isb"].includes(role),
  /** include_inactive=true sur /programs */
  viewInactivePrograms: (role: Role) =>
    ["admin", "direction", "responsable_academique_iit", "responsable_academique_isb"].includes(role),
  /** PATCH /equivalences/{id}/review */
  reviewEquivalences: (role: Role) =>
    ["admin", "responsable_academique_iit", "responsable_academique_isb"].includes(role),
  /** Gestion d'une formation d'une institution donnée */
  manageInstitution: (role: Role, institution: Institution) => {
    if (role === "admin") return true;
    const own = roleInstitution(role);
    return own !== null && own === institution;
  },
};
