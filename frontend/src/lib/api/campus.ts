import type {
  AcademicProfileIn,
  AcademicProfileOut,
  AdminCreateUserIn,
  ApplicationIn,
  ApplicationOut,
  ApplicationStatus,
  ApplicationStatusIn,
  ChatResponse,
  ConversationIn,
  ConversationOut,
  DashboardStatsOut,
  DocumentIn,
  DocumentOut,
  EquivalenceIn,
  EquivalenceOut,
  EquivalenceReviewIn,
  Institution,
  InterviewIn,
  InterviewOut,
  InterviewResultIn,
  InterviewResultOut,
  LinkOut,
  LoginIn,
  MessageOut,
  RegisterIn,
  RoleInfoOut,
  SessionInfo,
  SessionOut,
  TokenOut,
  UserActiveIn,
  UserOut,
} from "@/lib/types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export class CampusApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "CampusApiError";
  }
}

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  sessionToken?: string;
  accessToken?: string;
}

function formatDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  // Erreurs de validation FastAPI (422) : [{loc, msg, type}, …]
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (!item || typeof item !== "object") return null;
        const { msg, loc } = item as { msg?: unknown; loc?: unknown };
        if (typeof msg !== "string") return null;
        const field = Array.isArray(loc) ? loc.filter((p) => p !== "body").join(".") : "";
        return field ? `${field} : ${msg}` : msg;
      })
      .filter(Boolean);
    if (messages.length) return messages.join(" · ");
  }
  return null;
}

async function request<T>(path: string, options: RequestOptions = {}) {
  const headers = new Headers();
  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
  }
  if (options.sessionToken) {
    headers.set("X-Session-Token", options.sessionToken);
  }
  if (options.accessToken) {
    headers.set("Authorization", `Bearer ${options.accessToken}`);
  }

  let response: Response;
  try {
    response = await fetch(new URL(path, API_BASE_URL), {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      cache: "no-store",
    });
  } catch {
    throw new CampusApiError(
      `Impossible de joindre l’API SmartCampus (${API_BASE_URL}). Vérifiez que le Backend est démarré.`,
      0,
    );
  }

  if (!response.ok) {
    let detail: string | null = null;
    try {
      const result = (await response.json()) as { detail?: unknown };
      detail = formatDetail(result.detail);
    } catch {
      detail = null;
    }
    throw new CampusApiError(
      detail ?? `L’API SmartCampus a répondu avec le statut ${response.status}.`,
      response.status,
    );
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function pagination(limit: number, offset: number) {
  return new URLSearchParams({ limit: String(limit), offset: String(offset) });
}

// ─── Sessions visiteur ────────────────────────────────────────────────────────

export function createVisitorSession() {
  return request<SessionOut>("/sessions", { method: "POST" });
}

export function getVisitorSession(sessionToken: string) {
  return request<SessionInfo>("/sessions/me", { sessionToken });
}

export function linkVisitorSession(sessionToken: string, accessToken: string) {
  return request<LinkOut>("/sessions/link", {
    method: "POST",
    sessionToken,
    accessToken,
  });
}

// ─── Conversations & messages ────────────────────────────────────────────────

export function createConversation(
  title: ConversationIn["title"],
  sessionToken: string,
  accessToken?: string,
) {
  return request<ConversationOut>("/conversations", {
    method: "POST",
    body: { title } satisfies ConversationIn,
    sessionToken,
    accessToken,
  });
}

export function getConversations(
  sessionToken: string | undefined,
  accessToken?: string,
  offset = 0,
  limit = 50,
) {
  return request<ConversationOut[]>(
    `/conversations?${pagination(limit, offset)}`,
    { sessionToken, accessToken },
  );
}

export function getConversation(
  conversationId: string,
  sessionToken: string | undefined,
  accessToken?: string,
) {
  return request<ConversationOut>(
    `/conversations/${encodeURIComponent(conversationId)}`,
    { sessionToken, accessToken },
  );
}

export function getMessages(
  conversationId: string,
  sessionToken: string | undefined,
  accessToken?: string,
) {
  return request<MessageOut[]>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    { sessionToken, accessToken },
  );
}

export function sendMessage(
  conversationId: string,
  content: string,
  sessionToken: string | undefined,
  accessToken?: string,
) {
  return request<ChatResponse>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    { method: "POST", body: { content }, sessionToken, accessToken },
  );
}

// ─── Authentification ─────────────────────────────────────────────────────────

export function registerCandidate(body: RegisterIn, sessionToken: string) {
  return request<TokenOut>("/auth/register", {
    method: "POST",
    body,
    sessionToken,
  });
}

export function loginUser(body: LoginIn, sessionToken?: string) {
  return request<TokenOut>("/auth/login", {
    method: "POST",
    body,
    sessionToken,
  });
}

export function getCurrentUser(accessToken: string) {
  return request<UserOut>("/auth/me", { accessToken });
}

export function getPublicRoles() {
  return request<RoleInfoOut[]>("/auth/roles");
}

// ─── Candidatures (filtrées par rôle côté Backend) ───────────────────────────

export interface ApplicationFilters {
  status?: ApplicationStatus;
  program_id?: string;
  academic_year?: string;
  limit?: number;
  offset?: number;
}

export function getApplications(
  accessToken: string,
  filters: ApplicationFilters = {},
) {
  const params = pagination(filters.limit ?? 200, filters.offset ?? 0);
  if (filters.status) params.set("status", filters.status);
  if (filters.program_id) params.set("program_id", filters.program_id);
  if (filters.academic_year) params.set("academic_year", filters.academic_year);
  return request<ApplicationOut[]>(`/applications?${params}`, { accessToken });
}

/** Alias candidat : le Backend ne renvoie que ses propres dossiers. */
export function getMyApplications(accessToken: string, offset = 0, limit = 200) {
  return getApplications(accessToken, { offset, limit });
}

export function getApplication(applicationId: string, accessToken: string) {
  return request<ApplicationOut>(
    `/applications/${encodeURIComponent(applicationId)}`,
    { accessToken },
  );
}

export const getMyApplication = getApplication;

export function createApplication(body: ApplicationIn, accessToken: string) {
  return request<ApplicationOut>("/applications", {
    method: "POST",
    body,
    accessToken,
  });
}

export function updateApplicationNotes(
  applicationId: string,
  notes: string,
  accessToken: string,
) {
  return request<ApplicationOut>(
    `/applications/${encodeURIComponent(applicationId)}`,
    { method: "PATCH", body: { notes }, accessToken },
  );
}

export function submitApplication(applicationId: string, accessToken: string) {
  return request<ApplicationOut>(
    `/applications/${encodeURIComponent(applicationId)}/submit`,
    { method: "POST", accessToken },
  );
}

export function updateApplicationStatus(
  applicationId: string,
  body: ApplicationStatusIn,
  accessToken: string,
) {
  return request<ApplicationOut>(
    `/applications/${encodeURIComponent(applicationId)}/status`,
    { method: "PATCH", body, accessToken },
  );
}

// ─── Documents ────────────────────────────────────────────────────────────────

export function getApplicationDocuments(applicationId: string, accessToken: string) {
  return request<DocumentOut[]>(
    `/applications/${encodeURIComponent(applicationId)}/documents`,
    { accessToken },
  );
}

export function addApplicationDocument(
  applicationId: string,
  body: DocumentIn,
  accessToken: string,
) {
  return request<DocumentOut>(
    `/applications/${encodeURIComponent(applicationId)}/documents`,
    { method: "POST", body, accessToken },
  );
}

export function verifyDocument(
  documentId: string,
  isVerified: boolean,
  accessToken: string,
) {
  return request<DocumentOut>(
    `/documents/${encodeURIComponent(documentId)}/verify?is_verified=${isVerified}`,
    { method: "PATCH", accessToken },
  );
}

// ─── Entretiens ───────────────────────────────────────────────────────────────

export function getInterview(applicationId: string, accessToken: string) {
  return request<InterviewOut>(
    `/applications/${encodeURIComponent(applicationId)}/interview`,
    { accessToken },
  );
}

export function scheduleInterview(
  applicationId: string,
  body: InterviewIn,
  accessToken: string,
) {
  return request<InterviewOut>(
    `/applications/${encodeURIComponent(applicationId)}/interview`,
    { method: "POST", body, accessToken },
  );
}

export function getInterviewResult(applicationId: string, accessToken: string) {
  return request<InterviewResultOut>(
    `/applications/${encodeURIComponent(applicationId)}/interview/result`,
    { accessToken },
  );
}

export function recordInterviewResult(
  applicationId: string,
  body: InterviewResultIn,
  accessToken: string,
) {
  return request<InterviewResultOut>(
    `/applications/${encodeURIComponent(applicationId)}/interview/result`,
    { method: "POST", body, accessToken },
  );
}

/** Renvoie null si la ressource n'existe pas encore (404). */
export async function orNull<T>(promise: Promise<T>): Promise<T | null> {
  try {
    return await promise;
  } catch (error) {
    if (error instanceof CampusApiError && error.status === 404) return null;
    throw error;
  }
}

// ─── Profil académique & équivalences ────────────────────────────────────────

export function getAcademicProfile(accessToken: string) {
  return request<AcademicProfileOut>("/users/me/academic-profile", { accessToken });
}

export function saveAcademicProfile(body: AcademicProfileIn, accessToken: string) {
  return request<AcademicProfileOut>("/users/me/academic-profile", {
    method: "POST",
    body,
    accessToken,
  });
}

export function getEquivalences(accessToken: string) {
  return request<EquivalenceOut[]>("/equivalences", { accessToken });
}

export function createEquivalence(body: EquivalenceIn, accessToken: string) {
  return request<EquivalenceOut>("/equivalences", {
    method: "POST",
    body,
    accessToken,
  });
}

export function reviewEquivalence(
  equivalenceId: string,
  body: EquivalenceReviewIn,
  accessToken: string,
) {
  return request<EquivalenceOut>(
    `/equivalences/${encodeURIComponent(equivalenceId)}/review`,
    { method: "PATCH", body, accessToken },
  );
}

// ─── Tableau de bord (personnel) ──────────────────────────────────────────────

export function getDashboardStats(accessToken: string, institution?: Institution) {
  const query = institution ? `?institution=${institution}` : "";
  return request<DashboardStatsOut>(`/dashboard/stats${query}`, { accessToken });
}

// ─── Administration ───────────────────────────────────────────────────────────

export function getAdminUsers(accessToken: string, offset = 0, limit = 200) {
  return request<UserOut[]>(`/admin/users?${pagination(limit, offset)}`, {
    accessToken,
  });
}

export function createAdminUser(body: AdminCreateUserIn, accessToken: string) {
  return request<UserOut>("/admin/users", {
    method: "POST",
    body,
    accessToken,
  });
}

export function setAdminUserActive(
  userId: string,
  body: UserActiveIn,
  accessToken: string,
) {
  return request<UserOut>(`/admin/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body,
    accessToken,
  });
}

export function getAdminRoles(accessToken: string) {
  return request<RoleInfoOut[]>("/admin/roles", { accessToken });
}

export function triggerCatalogSync(accessToken: string) {
  return request<Record<string, unknown>>("/admin/sync-catalog", {
    method: "POST",
    accessToken,
  });
}
