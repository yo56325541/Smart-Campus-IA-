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
  DocumentType,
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
  OrientationStartOut,
  OfficialDocumentOut,
  VectorSyncStatusOut,
  VectorSyncRunOut,
  InterviewSlotOut,
  EquivalencePreAnalysis,
  CompetenceTurnOut,
  NotificationOut,
  StatusHistoryOut,
  RegisterIn,
  RoleInfoOut,
  SessionInfo,
  SessionOut,
  TokenOut,
  UserActiveIn,
  UserOut,
} from "@/lib/types";

// Navigateur : NEXT_PUBLIC_API_URL. Rendu serveur (conteneur Docker) : API_INTERNAL_URL si définie, car
// « localhost » y désigne le conteneur du frontend et non l'API.
const PUBLIC_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
export const API_BASE_URL =
  typeof window === "undefined"
    ? (process.env.API_INTERNAL_URL ?? PUBLIC_API_URL)
    : PUBLIC_API_URL;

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
  /** Envoi multipart (dépôt de fichier) : remplace body. */
  form?: FormData;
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
  if (options.body !== undefined && !options.form) {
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
      body: options.form ?? (options.body === undefined ? undefined : JSON.stringify(options.body)),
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

/**
 * Mode étudiant : le Backend pose la question d'orientation en attente dans la conversation
 * (idempotent). Pour un visiteur, il répond `mode: "visitor"` sans aucune question académique.
 */
export function startOrientation(
  conversationId: string,
  sessionToken: string | undefined,
  accessToken?: string,
) {
  return request<OrientationStartOut>(
    `/conversations/${encodeURIComponent(conversationId)}/orientation/start`,
    { method: "POST", sessionToken, accessToken },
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

export interface StreamHandlers {
  /** Message de l'utilisateur enregistré par le Backend. */
  onUserMessage?: (message: MessageOut) => void;
  /** Morceau de texte de la réponse, au fil de la génération. */
  onToken?: (chunk: string) => void;
}

/** Découpe un flux Server-Sent Events en événements { event, data }. */
export function parseSseEvents(buffer: string): {
  events: { event: string; data: string }[];
  rest: string;
} {
  const blocks = buffer.replace(/\r\n/g, "\n").split("\n\n");
  const rest = blocks.pop() ?? "";
  const events = blocks
    .map((block) => {
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
      }
      return { event, data: data.join("\n") };
    })
    .filter((item) => item.data);
  return { events, rest };
}

/**
 * Envoie un message et reçoit la réponse en flux (POST /conversations/{id}/messages/stream).
 * Le texte s'affiche dès les premiers mots ; la réponse finale (contrôlée et enregistrée par le Backend)
 * remplace ensuite le texte affiché.
 */
export async function sendMessageStream(
  conversationId: string,
  content: string,
  sessionToken: string | undefined,
  accessToken: string | undefined,
  handlers: StreamHandlers = {},
): Promise<ChatResponse> {
  const headers = new Headers({ "Content-Type": "application/json", Accept: "text/event-stream" });
  if (sessionToken) headers.set("X-Session-Token", sessionToken);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);

  let response: Response;
  try {
    response = await fetch(
      new URL(`/conversations/${encodeURIComponent(conversationId)}/messages/stream`, API_BASE_URL),
      { method: "POST", headers, body: JSON.stringify({ content }), cache: "no-store" },
    );
  } catch {
    throw new CampusApiError(
      `Impossible de joindre l’API SmartCampus (${API_BASE_URL}). Vérifiez que le Backend est démarré.`,
      0,
    );
  }
  if (!response.ok || !response.body) {
    let detail: string | null = null;
    try {
      detail = formatDetail(((await response.json()) as { detail?: unknown }).detail);
    } catch {
      detail = null;
    }
    throw new CampusApiError(
      detail ?? `L’API SmartCampus a répondu avec le statut ${response.status}.`,
      response.status,
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let userMessage: MessageOut | null = null;
  let assistantMessage: MessageOut | null = null;
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const { events, rest } = parseSseEvents(done ? `${buffer}\n\n` : buffer);
    buffer = rest;
    for (const { event, data } of events) {
      const payload = JSON.parse(data) as Record<string, unknown>;
      if (event === "user_message") {
        userMessage = payload as unknown as MessageOut;
        handlers.onUserMessage?.(userMessage);
      } else if (event === "token") {
        handlers.onToken?.(String(payload.content ?? ""));
      } else if (event === "done") {
        assistantMessage = payload.assistant_message as MessageOut;
      } else if (event === "error") {
        throw new CampusApiError(
          String(payload.message ?? "La génération de la réponse a échoué."),
          Number(payload.status_code ?? 500),
        );
      }
    }
    if (done) break;
  }
  if (!userMessage || !assistantMessage) {
    throw new CampusApiError("La réponse de l’assistant est incomplète.", 500);
  }
  return { user_message: userMessage, assistant_message: assistantMessage };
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


// ─── Documents officiels & base vectorielle (SA-40 à SA-50) ─────────────────

export function getOfficialDocuments(accessToken: string, includeUnpublished = true) {
  const query = new URLSearchParams({ include_unpublished: String(includeUnpublished), limit: "500" });
  return request<OfficialDocumentOut[]>(`/official-documents?${query}`, { accessToken });
}

export function uploadOfficialDocument(form: FormData, accessToken: string) {
  return request<OfficialDocumentOut>("/official-documents/upload", { method: "POST", form, accessToken });
}

export function setOfficialDocumentPublished(slug: string, published: boolean, accessToken: string) {
  return request<OfficialDocumentOut>(
    `/official-documents/${encodeURIComponent(slug)}/${published ? "publish" : "unpublish"}`,
    { method: "POST", accessToken },
  );
}

export function deleteOfficialDocument(slug: string, accessToken: string) {
  return request<void>(`/official-documents/${encodeURIComponent(slug)}`, { method: "DELETE", accessToken });
}

export function getVectorSyncStatus(accessToken: string) {
  return request<VectorSyncStatusOut>("/admin/vector-sync/status", { accessToken });
}

export function runVectorSync(accessToken: string) {
  return request<VectorSyncRunOut>("/admin/vector-sync/run", { method: "POST", accessToken });
}

// ─── Créneaux d'entretien, dépôt de fichiers (SA-73, SA-42) ──────────────────

export function getInterviewSlots(accessToken: string, institution?: string) {
  const query = institution ? `?${new URLSearchParams({ institution })}` : "";
  return request<InterviewSlotOut[]>(`/interview-slots${query}`, { accessToken });
}

export function bookInterview(applicationId: string, slotId: string, accessToken: string) {
  return request<InterviewOut>(`/applications/${encodeURIComponent(applicationId)}/interview/book`, {
    method: "POST",
    body: { slot_id: slotId },
    accessToken,
  });
}

export function cancelInterview(applicationId: string, accessToken: string) {
  return request<InterviewOut>(`/applications/${encodeURIComponent(applicationId)}/interview/cancel`, {
    method: "POST",
    accessToken,
  });
}

export function uploadApplicationFile(
  applicationId: string,
  file: File,
  documentType: DocumentType,
  accessToken: string,
) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  return request<DocumentOut>(`/applications/${encodeURIComponent(applicationId)}/documents/upload`, {
    method: "POST",
    form,
    accessToken,
  });
}

// ─── Pré-analyse des équivalences, rapport de compétences (SA-69, SA-77) ─────

export function previewEquivalence(body: EquivalenceIn, accessToken: string) {
  return request<EquivalencePreAnalysis>("/equivalences/pre-analysis", { method: "POST", body, accessToken });
}

export function getCompetenceReport(accessToken: string) {
  return request<CompetenceTurnOut>("/users/me/competence-report", { accessToken });
}

/** Télécharge le fichier d'une pièce (authentifié) et l'ouvre dans un nouvel onglet. */
export async function openDocumentFile(documentId: string, accessToken: string) {
  const response = await fetch(new URL(`/documents/${encodeURIComponent(documentId)}/file`, API_BASE_URL), {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new CampusApiError("Fichier indisponible pour ce document.", response.status);
  }
  const url = URL.createObjectURL(await response.blob());
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

// ─── Confirmations, rappels et historique du dossier (SA-68) ─────────────────

export function getMyNotifications(accessToken: string) {
  return request<NotificationOut[]>("/users/me/notifications", { accessToken });
}

export function getApplicationHistory(applicationId: string, accessToken: string) {
  return request<StatusHistoryOut[]>(`/applications/${encodeURIComponent(applicationId)}/history`, {
    accessToken,
  });
}
