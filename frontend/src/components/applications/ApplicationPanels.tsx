"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CalendarDays, CheckCircle2, FileText, Gavel, Plus } from "lucide-react";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select, Textarea } from "@/components/ui/Input";
import {
  addApplicationDocument,
  getApplicationDocuments,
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
    setBusy(true);
    setError(null);
    try {
      const created = await addApplicationDocument(
        applicationId,
        {
          document_type: String(values.get("document_type")) as DocumentType,
          filename: String(values.get("filename") ?? "").trim(),
          file_path: String(values.get("file_path") ?? "").trim(),
        },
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
                </p>
              </div>
              <div className="flex items-center gap-2">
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
          <Input label="Nom du fichier" name="filename" maxLength={255} required />
          <Input
            label="Lien / chemin du fichier (facultatif)"
            name="file_path"
            maxLength={500}
            className="sm:col-span-2"
          />
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" loading={busy} leftIcon={<Plus className="h-4 w-4" />}>
              Ajouter le document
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
}: {
  applicationId: string;
  accessToken: string;
  canManage: boolean;
}) {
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

      {loaded && !interview && !canManage && (
        <p className="mt-4 text-sm text-text-muted">Aucun entretien programmé pour le moment.</p>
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
