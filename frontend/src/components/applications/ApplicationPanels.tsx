"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CalendarDays, CheckCircle2, FileText, Gavel, Plus } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select, Textarea } from "@/components/ui/Input";
import {
  bookInterview,
  cancelInterview,
  getApplicationDocuments,
  getInterviewSlots,
  openDocumentFile,
  uploadApplicationFile,
  getInterview,
  getInterviewResult,
  orNull,
  recordInterviewResult,
  scheduleInterview,
  verifyDocument,
} from "@/lib/api/campus";
import type {
  DocumentOut,
  DocumentType,
  InterviewOut,
  InterviewResultOut,
  InterviewSlotOut,
  InterviewStatus,
  InterviewType,
  JuryDecision,
} from "@/lib/types";

function errorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback;
}

function formatDateTime(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fr-FR", {
    dateStyle: "long",
    timeStyle: "short",
  }).format(date);
}

export const documentTypeLabels: Record<DocumentType, string> = {
  diplome: "Diplôme",
  releve_notes: "Relevé de notes",
  cin: "Carte d’identité",
  cv: "CV",
  autre: "Autre",
};

export const interviewStatusLabels: Record<InterviewStatus, string> = {
  programme: "Programmé",
  confirme: "Confirmé",
  effectue: "Effectué",
  annule: "Annulé",
};

export const interviewTypeLabels: Record<InterviewType, string> = {
  en_ligne: "En ligne",
  presentiel: "Présentiel",
};

export const decisionLabels: Record<JuryDecision, string> = {
  favorable: "Favorable",
  defavorable: "Défavorable",
  liste_attente: "Liste d’attente",
};

// ─── Documents ────────────────────────────────────────────────────────────────

export function DocumentsPanel({
  applicationId,
  accessToken,
  canAdd,
  canVerify,
}: {
  applicationId: string;
  accessToken: string;
  canAdd: boolean;
  canVerify: boolean;
}) {
  const [documents, setDocuments] = useState<DocumentOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    getApplicationDocuments(applicationId, accessToken)
      .then((result) => active && setDocuments(result))
      .catch((reason: unknown) =>
        active && setError(errorMessage(reason, "Chargement des documents impossible.")),
      );
    return () => {
      active = false;
    };
  }, [accessToken, applicationId]);

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const file = values.get("file");
    if (!(file instanceof File) || file.size === 0) {
      setError("Choisissez un fichier à déposer.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      // Dépôt réel du fichier : contrôlé (type, taille) et enregistré par le Backend
      const created = await uploadApplicationFile(
        applicationId,
        file,
        String(values.get("document_type")) as DocumentType,
        accessToken,
      );
      setDocuments((current) => [...(current ?? []), created]);
      form.reset();
    } catch (reason) {
      setError(errorMessage(reason, "Ajout du document impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function handleVerify(document: DocumentOut) {
    setBusy(true);
    setError(null);
    try {
      const updated = await verifyDocument(document.id, !document.is_verified, accessToken);
      setDocuments((current) =>
        current?.map((item) => (item.id === updated.id ? updated : item)) ?? null,
      );
    } catch (reason) {
      setError(errorMessage(reason, "Vérification impossible."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="flex items-center gap-2 text-lg font-bold text-navy-800">
        <FileText className="h-5 w-5 text-turquoise-700" aria-hidden="true" />
        Pièces justificatives
      </h2>
      {error && (
        <Alert variant="error" className="mt-4">
          {error}
        </Alert>
      )}
      {documents === null && !error && (
        <div className="mt-4 h-12 animate-pulse rounded-lg bg-navy-50" />
      )}
      {documents?.length === 0 && (
        <p className="mt-4 text-sm text-text-muted">Aucun document déposé.</p>
      )}
      {documents && documents.length > 0 && (
        <ul className="mt-4 divide-y divide-border">
          {documents.map((document) => (
            <li
              key={document.id}
              className="flex flex-wrap items-center justify-between gap-3 py-3"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-navy-800">
                  {document.filename}
                </p>
                <p className="text-xs text-text-muted">
                  {documentTypeLabels[document.document_type]} · v
                  {document.current_version}
                  {document.file_size > 0 && ` · ${Math.max(1, Math.round(document.file_size / 1024))} Ko`}
                </p>
              </div>
              <div className="flex items-center gap-2">
                {document.file_size > 0 && (
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      void openDocumentFile(document.id, accessToken).catch((reason: unknown) =>
                        setError(errorMessage(reason, "Fichier indisponible.")),
                      )
                    }
                  >
                    Ouvrir
                  </Button>
                )}
                <Badge variant={document.is_verified ? "success" : "warning"} size="sm">
                  {document.is_verified ? "Vérifié" : "En attente"}
                </Badge>
                {canVerify && (
                  <Button
                    size="sm"
                    variant="ghost"
                    disabled={busy}
                    onClick={() => void handleVerify(document)}
                    leftIcon={<CheckCircle2 className="h-4 w-4" />}
                  >
                    {document.is_verified ? "Invalider" : "Valider"}
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {canAdd && (
        <form onSubmit={handleAdd} className="mt-5 grid gap-3 border-t border-border pt-5 sm:grid-cols-2">
          <Select label="Type" name="document_type" defaultValue="diplome">
            {Object.entries(documentTypeLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
          <label className="flex flex-col gap-1.5 text-sm font-medium text-navy-800">
            Fichier (PDF, image, DOCX — 10 Mo max.)
            <input
              type="file"
              name="file"
              required
              accept=".pdf,.png,.jpg,.jpeg,.docx,.txt"
              className="min-h-10 rounded-lg border border-border bg-white px-3 py-2 text-sm text-navy-800 file:mr-3 file:rounded-md file:border-0 file:bg-navy-50 file:px-3 file:py-1 file:text-sm file:font-semibold file:text-navy-800"
            />
          </label>
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" loading={busy} leftIcon={<Plus className="h-4 w-4" />}>
              Déposer le fichier
            </Button>
          </div>
        </form>
      )}
    </Card>
  );
}

// ─── Entretien & résultat ────────────────────────────────────────────────────

export function InterviewPanel({
  applicationId,
  accessToken,
  canManage,
  canBook = false,
}: {
  applicationId: string;
  accessToken: string;
  canManage: boolean;
  /** Candidat dont le dossier est soumis : réservation d'un créneau libre (SA-73). */
  canBook?: boolean;
}) {
  const [slots, setSlots] = useState<InterviewSlotOut[] | null>(null);
  const [interview, setInterview] = useState<InterviewOut | null>(null);
  const [result, setResult] = useState<InterviewResultOut | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [it, res] = await Promise.all([
      orNull(getInterview(applicationId, accessToken)),
      orNull(getInterviewResult(applicationId, accessToken)),
    ]);
    return { it, res };
  }, [accessToken, applicationId]);

  useEffect(() => {
    let active = true;
    load()
      .then(({ it, res }) => {
        if (!active) return;
        setInterview(it);
        setResult(res);
      })
      .catch((reason: unknown) =>
        active && setError(errorMessage(reason, "Chargement de l’entretien impossible.")),
      )
      .finally(() => active && setLoaded(true));
    return () => {
      active = false;
    };
  }, [load]);

  const needsSlot = canBook && loaded && (!interview || interview.status === "annule");

  useEffect(() => {
    if (!needsSlot) return;
    let active = true;
    getInterviewSlots(accessToken)
      .then((result) => active && setSlots(result))
      .catch((reason: unknown) =>
        active && setError(errorMessage(reason, "Chargement des créneaux impossible.")),
      );
    return () => {
      active = false;
    };
  }, [accessToken, needsSlot]);

  async function handleBook(slotId: string) {
    setBusy(true);
    setError(null);
    try {
      setInterview(await bookInterview(applicationId, slotId, accessToken));
    } catch (reason) {
      setError(errorMessage(reason, "Réservation impossible."));
      setSlots(await getInterviewSlots(accessToken).catch(() => slots));
    } finally {
      setBusy(false);
    }
  }

  async function handleCancel() {
    setBusy(true);
    setError(null);
    try {
      setInterview(await cancelInterview(applicationId, accessToken));
    } catch (reason) {
      setError(errorMessage(reason, "Annulation impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function handleSchedule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const when = String(values.get("scheduled_at") ?? "");
    setBusy(true);
    setError(null);
    try {
      setInterview(
        await scheduleInterview(
          applicationId,
          {
            scheduled_at: new Date(when).toISOString(),
            duration_minutes: Number(values.get("duration_minutes") ?? 30),
            interview_type: String(values.get("interview_type")) as InterviewType,
            location_or_link: String(values.get("location_or_link") ?? "").trim(),
            notes: String(values.get("notes") ?? "").trim(),
          },
          accessToken,
        ),
      );
    } catch (reason) {
      setError(errorMessage(reason, "Programmation impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function handleResult(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const score = (name: string) => {
      const raw = String(values.get(name) ?? "").trim();
      return raw === "" ? null : raw;
    };
    setBusy(true);
    setError(null);
    try {
      setResult(
        await recordInterviewResult(
          applicationId,
          {
            technical_score: score("technical_score"),
            motivation_score: score("motivation_score"),
            language_score: score("language_score"),
            decision: String(values.get("decision")) as JuryDecision,
            jury_feedback: String(values.get("jury_feedback") ?? "").trim(),
          },
          accessToken,
        ),
      );
      setInterview((current) => (current ? { ...current, status: "effectue" } : current));
    } catch (reason) {
      setError(errorMessage(reason, "Enregistrement du résultat impossible."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <h2 className="flex items-center gap-2 text-lg font-bold text-navy-800">
        <CalendarDays className="h-5 w-5 text-turquoise-700" aria-hidden="true" />
        Entretien
      </h2>
      {error && (
        <Alert variant="error" className="mt-4">
          {error}
        </Alert>
      )}
      {!loaded && <div className="mt-4 h-12 animate-pulse rounded-lg bg-navy-50" />}

      {loaded && !interview && !canManage && !canBook && (
        <p className="mt-4 text-sm text-text-muted">Aucun entretien programmé pour le moment.</p>
      )}

      {needsSlot && (
        <div className="mt-4">
          <p className="text-sm text-navy-800">Choisissez un créneau libre pour votre entretien :</p>
          {slots === null ? (
            <div className="mt-3 h-12 animate-pulse rounded-lg bg-navy-50" />
          ) : slots.length === 0 ? (
            <p className="mt-3 text-sm text-text-muted">
              Aucun créneau libre pour le moment : de nouveaux créneaux seront ouverts par le responsable
              des entretiens.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-border">
              {slots.map((slot) => (
                <li key={slot.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                  <span className="text-sm text-navy-800">
                    {formatDateTime(slot.starts_at)} · {interviewTypeLabels[slot.interview_type]} ·{" "}
                    {slot.duration_minutes} min
                  </span>
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => void handleBook(slot.id)}>
                    Réserver
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}

      {loaded && interview && (
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs font-semibold uppercase text-text-muted">Date</dt>
            <dd className="font-medium text-navy-800">{formatDateTime(interview.scheduled_at)}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-text-muted">Statut</dt>
            <dd>
              <Badge variant={interview.status === "effectue" ? "success" : "info"} size="sm">
                {interviewStatusLabels[interview.status]}
              </Badge>
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-text-muted">Modalité</dt>
            <dd className="text-navy-800">
              {interviewTypeLabels[interview.interview_type]} · {interview.duration_minutes} min
            </dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-text-muted">Lieu / lien</dt>
            <dd className="break-all text-navy-800">{interview.location_or_link || "—"}</dd>
          </div>
          {interview.notes && (
            <div className="sm:col-span-2">
              <dt className="text-xs font-semibold uppercase text-text-muted">Notes</dt>
              <dd className="whitespace-pre-wrap text-navy-800">{interview.notes}</dd>
            </div>
          )}
          {canBook && interview.status === "programme" && (
            <div className="sm:col-span-2">
              <Button size="sm" variant="ghost" loading={busy} onClick={() => void handleCancel()}>
                Annuler ce rendez-vous (au plus tard 24 h avant)
              </Button>
            </div>
          )}
        </dl>
      )}

      {loaded && !interview && canManage && (
        <form onSubmit={handleSchedule} className="mt-4 grid gap-3 sm:grid-cols-2">
          <Input label="Date et heure" name="scheduled_at" type="datetime-local" required />
          <Input
            label="Durée (minutes)"
            name="duration_minutes"
            type="number"
            min={10}
            max={180}
            defaultValue={30}
          />
          <Select label="Modalité" name="interview_type" defaultValue="en_ligne">
            <option value="en_ligne">En ligne</option>
            <option value="presentiel">Présentiel</option>
          </Select>
          <Input label="Lieu ou lien" name="location_or_link" maxLength={300} />
          <Textarea label="Notes" name="notes" maxLength={1000} className="sm:col-span-2" />
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" loading={busy}>
              Programmer l’entretien
            </Button>
          </div>
        </form>
      )}

      {loaded && result && (
        <div className="mt-5 border-t border-border pt-4">
          <h3 className="flex items-center gap-2 font-semibold text-navy-800">
            <Gavel className="h-4 w-4 text-turquoise-700" /> Résultat du jury
          </h3>
          <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-4">
            {[
              ["Technique", result.technical_score],
              ["Motivation", result.motivation_score],
              ["Langue", result.language_score],
              ["Moyenne", result.overall_score],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs font-semibold uppercase text-text-muted">{label}</dt>
                <dd className="font-medium text-navy-800">{value ?? "—"}/20</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-sm">
            Décision :{" "}
            <Badge
              variant={
                result.decision === "favorable"
                  ? "success"
                  : result.decision === "defavorable"
                    ? "danger"
                    : "warning"
              }
              size="sm"
            >
              {decisionLabels[result.decision]}
            </Badge>
          </p>
          {result.jury_feedback && (
            <p className="mt-2 whitespace-pre-wrap text-sm text-navy-800">{result.jury_feedback}</p>
          )}
        </div>
      )}

      {loaded && interview && !result && canManage && (
        <form onSubmit={handleResult} className="mt-5 grid gap-3 border-t border-border pt-4 sm:grid-cols-3">
          {[
            ["technical_score", "Note technique"],
            ["motivation_score", "Note motivation"],
            ["language_score", "Note langue"],
          ].map(([name, label]) => (
            <Input key={name} label={label} name={name} type="number" min={0} max={20} step="0.25" />
          ))}
          <Select label="Décision" name="decision" defaultValue="favorable">
            {Object.entries(decisionLabels).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
          <Textarea
            label="Avis du jury"
            name="jury_feedback"
            maxLength={2000}
            className="sm:col-span-3"
          />
          <div className="sm:col-span-3">
            <Button type="submit" size="sm" loading={busy}>
              Enregistrer le résultat
            </Button>
          </div>
        </form>
      )}
    </Card>
  );
}
