/**
 * Types TypeScript alignés sur les schémas Pydantic du Backend FastAPI.
 * Source : app/schemas.py · app/models.py
 *
 * NE PAS modifier sans synchronisation avec le backend.
 */

// ─── Enums ────────────────────────────────────────────────────────────────────

export type Role =
  | "admin"
  | "candidat"
  | "responsable_academique_iit"
  | "responsable_academique_isb"
  | "responsable_entretien"
  | "direction";

export type Institution = "IIT" | "ISB";

export type ApplicationStatus =
  | "draft"
  | "submitted"
  | "under_review"
  | "accepted"
  | "rejected";

// ─── Auth ─────────────────────────────────────────────────────────────────────

export interface UserOut {
  id: string;             // UUID
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string | null; // ISO 8601
}

export interface TokenOut {
  access_token: string;
  token_type: "bearer";
  user: UserOut;
  linked_conversations: number;
}

export interface RegisterIn {
  email: string;
  password: string;       // 8-128 chars
  full_name: string;      // 0-120 chars
}

export interface LoginIn {
  email: string;
  password: string;       // 1-128 chars
}

// ─── Sessions Visiteur ────────────────────────────────────────────────────────

export interface SessionOut {
  session_token: string;
  expires_at: string;     // ISO 8601
}

export interface SessionInfo {
  id: string;             // UUID
  expires_at: string;     // ISO 8601
  linked: boolean;
}

export interface LinkOut {
  linked_conversations: number;
}

// ─── Conversations ────────────────────────────────────────────────────────────

export interface ConversationIn {
  title: string;          // 0-200 chars
}

export interface ConversationOut {
  id: string;             // UUID
  title: string;
  session_id: string;     // UUID
  user_id: string | null; // UUID
  created_at: string;     // ISO 8601
}

// ─── Programmes ───────────────────────────────────────────────────────────────

export interface ProgramOut {
  id: string;             // UUID
  slug: string;           // regex: ^[a-z0-9]+(-[a-z0-9]+)*$
  institution: Institution;
  level: string;          // ex: "licence", "prepa", "ingenierie"
  name: string;
  description: string;
  duration_years: number | null; // 1-10
  language: string;       // ex: "fr"
  careers: string;
  is_active: boolean;
}

export interface ProgramIn {
  slug: string;
  institution: Institution;
  level: string;
  name: string;
  description?: string;
  duration_years?: number | null;
  language?: string;
  careers?: string;
  is_active?: boolean;
}

export interface ProgramUpdate {
  institution?: Institution;
  level?: string;
  name?: string;
  description?: string;
  duration_years?: number | null;
  language?: string;
  careers?: string;
  is_active?: boolean;
}

// ─── Conditions d'admission ───────────────────────────────────────────────────

export interface ConditionOut {
  id: string;             // UUID
  program_id: string;     // UUID
  title: string;
  description: string;
  required_diploma: string | null; // max 120 chars
  min_average: string | null;      // Decimal 0-20 → string en JSON
  position: number;
}

export interface ConditionIn {
  title: string;          // 1-200 chars
  description?: string;
  required_diploma?: string | null;
  min_average?: string | null;     // "0.00" - "20.00"
  position?: number;
}

export interface ConditionUpdate {
  title?: string;
  description?: string;
  required_diploma?: string | null;
  min_average?: string | null;
  position?: number;
}

// ─── Tarifs ───────────────────────────────────────────────────────────────────

export interface TariffOut {
  id: string;             // UUID
  program_id: string;     // UUID
  academic_year: string;  // ex: "2026-2027"
  amount: string;         // Decimal → string en JSON
  registration_fee: string | null;
  currency: string;       // 3 chars, ex: "TND"
  payment_terms: string | null;
}

export interface TariffIn {
  academic_year: string;  // regex: ^\d{4}-\d{4}$
  amount: string;
  registration_fee?: string | null;
  currency?: string;
  payment_terms?: string | null;
}

export interface TariffUpdate {
  amount?: string;
  registration_fee?: string | null;
  currency?: string;
  payment_terms?: string | null;
}

// ─── Détail Programme (inclut conditions + tarifs) ───────────────────────────

export interface SpecialtyOut {
  id: string;
  program_id: string;
  name: string;
  code: string;
  description: string;
  is_active: boolean;
}

export interface CourseOut {
  id: string;
  program_id: string;
  code: string;
  name: string;
  semester: string;
  credits_ects: string;
  coefficient: string;
  hours_lectures: number;
  hours_tutorials: number;
  description: string;
  specialty_id: string | null;
}

export interface ProgramDetail extends ProgramOut {
  conditions: ConditionOut[];
  tariffs: TariffOut[];
  specialties?: SpecialtyOut[];
  courses?: CourseOut[];
}

// ─── Candidatures ─────────────────────────────────────────────────────────────

export interface ApplicationOut {
  id: string;             // UUID
  user_id: string;        // UUID
  program_id: string;     // UUID
  academic_year: string;  // ex: "2026-2027"
  status: ApplicationStatus;
  notes: string | null;
  created_at: string;     // ISO 8601
  updated_at: string;     // ISO 8601
  applicant_name?: string | null;
  applicant_email?: string | null;
  program_name?: string | null;
  program_slug?: string | null;
  program_institution?: Institution | null;
}

export interface ApplicationIn {
  program_id: string;     // UUID
  academic_year: string;  // ex: "2026-2027"
  notes?: string;         // max 1000 chars
}

export type ApplicationDetail = ApplicationOut;

export interface ApplicationStatusIn {
  status: ApplicationStatus;
}

// ─── Admin Utilisateurs ───────────────────────────────────────────────────────

export interface AdminCreateUserIn {
  email: string;
  password: string;       // 8-128 chars
  full_name?: string;
  role?: Role;            // défaut: "candidat"
}

export interface UserActiveIn {
  is_active: boolean;
}

// ─── Réponses API Génériques ──────────────────────────────────────────────────

export interface ApiError {
  detail: string;
}

export interface PaginationParams {
  limit?: number;         // 1-200, défaut 50
  offset?: number;        // ≥0, défaut 0
}

// ─── Filtres Programmes ───────────────────────────────────────────────────────

export interface ProgramFilters extends PaginationParams {
  institution?: Institution;
  level?: string;
  q?: string;
  include_inactive?: boolean;
}

// ─── Filtres Candidatures ─────────────────────────────────────────────────────

export interface ApplicationFilters extends PaginationParams {
  academic_year?: string;
  status?: ApplicationStatus;
  program_id?: string;
  user_id?: string;
}

// ─── Rôles ────────────────────────────────────────────────────────────────────

export interface RoleInfoOut {
  code: Role;
  title: string;
  description: string;
  institution: Institution | null;
  permissions: string[];
}

// ─── Messages / Dialogue LLM ─────────────────────────────────────────────────

export type MessageRole = "user" | "assistant" | "system";

export interface MessageOut {
  id: string;
  conversation_id: string;
  role: MessageRole;
  content: string;
  created_at: string;
}

export interface ChatResponse {
  user_message: MessageOut;
  assistant_message: MessageOut;
}

/** Entretien d'orientation du chatbot (mode étudiant connecté). */
export interface OrientationStatusOut {
  completed: boolean;
  answered: number;
  total: number;
  pending_step: string | null;
  recommendations: string[];
}

export interface OrientationStartOut {
  mode: "student" | "visitor";
  message: MessageOut | null;
  status: OrientationStatusOut | null;
}

// ─── Documents ────────────────────────────────────────────────────────────────

export type DocumentType = "diplome" | "releve_notes" | "cin" | "cv" | "autre";

export interface DocumentIn {
  document_type: DocumentType;
  filename: string;
  file_path?: string;
  mime_type?: string;
  file_size?: number;
}

export interface DocumentOut {
  id: string;
  application_id: string | null;
  user_id: string | null;
  document_type: DocumentType;
  filename: string;
  file_path: string;
  mime_type: string;
  file_size: number;
  current_version: number;
  is_verified: boolean;
  created_at: string;
}

// ─── Profil académique & équivalences ────────────────────────────────────────

export interface AcademicProfileIn {
  bac_section: string;
  bac_year: number | null;
  bac_average: string | null;
  highest_diploma: string;
  graduation_institution: string;
  graduation_year: number | null;
  notes: string;
}

export interface AcademicProfileOut extends AcademicProfileIn {
  id: string;
  user_id: string;
  bac_type?: string;
  favorite_subjects?: string;
  career_goals?: string;
  orientation_completed_at?: string | null;
  created_at: string;
  updated_at: string;
}

export type EquivalenceStatus = "pending" | "under_review" | "approved" | "rejected";

export interface EquivalenceIn {
  target_program_id: string;
  source_diploma: string;
  source_institution: string;
  source_country: string;
  requested_level: string;
}

export interface EquivalenceOut extends EquivalenceIn {
  id: string;
  user_id: string;
  status: EquivalenceStatus;
  decision_notes: string;
  reviewed_by: string | null;
  pre_analysis?: EquivalencePreAnalysis | null;
  created_at: string;
  updated_at: string;
}

export interface EquivalenceReviewIn {
  status: EquivalenceStatus;
  decision_notes: string;
}

// ─── Entretiens ───────────────────────────────────────────────────────────────

export type InterviewType = "en_ligne" | "presentiel";
export type InterviewStatus = "programme" | "confirme" | "effectue" | "annule";
export type JuryDecision = "favorable" | "defavorable" | "liste_attente";

export interface InterviewIn {
  scheduled_at: string;
  duration_minutes: number;
  interview_type: InterviewType;
  location_or_link: string;
  notes: string;
}

export interface InterviewOut extends InterviewIn {
  id: string;
  application_id: string;
  status: InterviewStatus;
  interviewer_id: string | null;
  created_at: string;
}

export interface InterviewResultIn {
  technical_score: string | null;
  motivation_score: string | null;
  language_score: string | null;
  decision: JuryDecision;
  jury_feedback: string;
}

export interface InterviewResultOut extends InterviewResultIn {
  id: string;
  interview_id: string;
  application_id: string;
  overall_score: string | null;
  evaluated_at: string;
}

// ─── Tableau de bord ──────────────────────────────────────────────────────────

export interface FunnelStats {
  visitors_sessions: number;
  conversations: number;
  orientations_advised: number;
  preinscriptions_submitted: number;
  interviews_scheduled: number;
  interviews_completed: number;
  inscriptions_accepted: number;
  conversion_rate_preinscription_pct: number;
  conversion_rate_interview_pct: number;
  conversion_rate_inscription_pct: number;
}

export interface InstitutionStats {
  total_programs: number;
  total_applications: number;
  submitted_applications: number;
  accepted_applications: number;
}

export interface ProgramDemandItem {
  program_id: string;
  slug: string;
  name: string;
  institution: Institution;
  level: string;
  applications_count: number;
}

export interface DashboardStatsOut {
  scope: string;
  institution_filter: Institution | null;
  total_users: number;
  total_conversations: number;
  total_messages: number;
  funnel: FunnelStats;
  applications_by_status: Record<string, number>;
  interviews_by_status: Record<string, number>;
  decisions_by_type: Record<string, number>;
  comparative_iit_vs_isb: Record<string, InstitutionStats>;
  most_demanded_programs: ProgramDemandItem[];
  pending_or_abandoned_dossiers_count: number;
}

// ─── Documents officiels & base vectorielle (SA-40 à SA-50) ─────────────────

export interface OfficialDocumentOut {
  id: string;
  slug: string;
  title: string;
  institution: string;
  doc_type: string;
  source_url: string;
  collected_at: string;
  verification_status: "non_verifie" | "verifie" | string;
  extraction_status: string;
  content: string;
  extra: Record<string, unknown> | null;
  content_hash: string;
  version: number;
  is_published: boolean;
  deleted_at: string | null;
  original_filename: string;
  mime_type: string;
  file_size: number;
  indexed_hash: string | null;
  indexed_at: string | null;
  created_at: string;
  updated_at: string;
  is_indexed: boolean;
}

export interface VectorSyncStatusOut {
  embedding_model: string;
  documents: number;
  published: number;
  indexed: number;
  chunks: number;
  pending_changes: { slug: string; action: string }[];
  tasks: Record<string, number>;
}

export interface VectorSyncRunOut {
  detected: number;
  processed: number;
  indexed: number;
  removed: number;
  skipped: number;
  failed: number;
  chunks: number;
  errors: string[];
}

// ─── Créneaux d'entretien (SA-73) ─────────────────────────────────────────────

export interface InterviewSlotOut {
  id: string;
  starts_at: string;
  duration_minutes: number;
  interview_type: InterviewType;
  location_or_link: string;
  institution: string | null;
  booked_application_id: string | null;
  booked_at: string | null;
  created_at: string;
}

// ─── Pré-analyse des équivalences (SA-69) ────────────────────────────────────

export interface EquivalencePreAnalysis {
  verdict: "favorable" | "a_examiner" | "defavorable";
  score: number;
  expected_level: string | null;
  requested_level: string | null;
  reasons: string[];
  checks: string[];
  disclaimer: string;
}

// ─── Entretien de compétences (SA-77) ─────────────────────────────────────────

export interface CompetenceReport {
  scores: Record<string, number>;
  levels: Record<string, string>;
  overall: number;
  strengths: string[];
  to_improve: string[];
  motivation_notes: string[];
  recommended_programs: string[];
  answered: number;
  generated_at: string;
  disclaimer: string;
}

export interface CompetenceTurnOut {
  status: string;
  message: string;
  question_index: number | null;
  total_questions: number | null;
  report: CompetenceReport | null;
}

// ─── Confirmations, rappels et historique du dossier (SA-68) ─────────────────

export interface NotificationOut {
  id: string;
  application_id: string | null;
  kind: "confirmation_rdv" | "rappel_rdv" | "annulation_rdv" | "statut" | string;
  channel: string;
  recipient: string;
  subject: string;
  body: string;
  status: string;
  scheduled_for: string;
  sent_at: string | null;
  error: string | null;
  created_at: string;
}

export interface StatusHistoryOut {
  id: string;
  application_id: string;
  old_status: string | null;
  new_status: string;
  changed_by: string | null;
  comment: string;
  created_at: string;
}
