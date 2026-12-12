"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { PreAnalysis } from "@/components/candidate/PreAnalysis";
import { Alert, ApiErrorAlert } from "@/components/ui/Alert";
import { CandidatePageHeader } from "@/components/candidate/CandidatePageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select, Textarea } from "@/components/ui/Input";
import { useCampus } from "@/components/providers/CampusProvider";
import {
  createEquivalence,
  getAcademicProfile,
  getCompetenceReport,
  getEquivalences,
  orNull,
  previewEquivalence,
  saveAcademicProfile,
} from "@/lib/api/campus";
import { getPrograms } from "@/lib/api/programs";
import {
  equivalenceStatusLabels,
  equivalenceVariant,
  formatCandidateDate,
  getCandidateErrorMessage,
} from "@/lib/candidate";
import { roleLabels } from "@/lib/roles";
import type {
  AcademicProfileIn,
  AcademicProfileOut,
  CompetenceReport,
  EquivalenceIn,
  EquivalenceOut,
  EquivalencePreAnalysis,
  ProgramOut,
} from "@/lib/types";

const competenceLabels: Record<string, string> = {
  logique: "Raisonnement logique",
  maths: "Calcul et mathématiques",
  informatique: "Bases d’informatique",
  gestion: "Gestion et économie",
  langues: "Langues (français / anglais)",
  motivation: "Motivation et projet",
};

function numberOrNull(value: FormDataEntryValue | null) {
  const raw = String(value ?? "").trim();
  return raw === "" ? null : Number(raw);
}

export default function CandidateProfilePage() {
  const { user, accessToken } = useCampus();
  const [profile, setProfile] = useState<AcademicProfileOut | null>(null);
  const [profileLoaded, setProfileLoaded] = useState(false);
  const [equivalences, setEquivalences] = useState<EquivalenceOut[] | null>(null);
  const [programs, setPrograms] = useState<ProgramOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingEquivalence, setSavingEquivalence] = useState(false);
  const [competence, setCompetence] = useState<CompetenceReport | null>(null);
  const [preview, setPreview] = useState<EquivalencePreAnalysis | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const equivalenceForm = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (!accessToken) return;
    let active = true;
    Promise.all([
      orNull(getAcademicProfile(accessToken)),
      getEquivalences(accessToken),
      getPrograms({ limit: 200 }),
      orNull(getCompetenceReport(accessToken)),
    ])
      .then(([academic, requests, catalog, competenceTurn]) => {
        if (!active) return;
        setCompetence(competenceTurn?.report ?? null);
        setProfile(academic);
        setEquivalences(requests);
        setPrograms(catalog);
      })
      .catch((reason: unknown) => active && setError(getCandidateErrorMessage(reason)))
      .finally(() => active && setProfileLoaded(true));
    return () => {
      active = false;
    };
  }, [accessToken]);

  async function handleProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    const values = new FormData(event.currentTarget);
    const average = String(values.get("bac_average") ?? "").trim();
    const body: AcademicProfileIn = {
      bac_section: String(values.get("bac_section") ?? "").trim(),
      bac_year: numberOrNull(values.get("bac_year")),
      bac_average: average === "" ? null : average,
      highest_diploma: String(values.get("highest_diploma") ?? "").trim(),
      graduation_institution: String(values.get("graduation_institution") ?? "").trim(),
      graduation_year: numberOrNull(values.get("graduation_year")),
      notes: String(values.get("notes") ?? "").trim(),
    };
    setSavingProfile(true);
    setError(null);
    setSuccess(null);
    try {
      setProfile(await saveAcademicProfile(body, accessToken));
      setSuccess("Votre profil académique a été enregistré.");
    } catch (reason) {
      setError(getCandidateErrorMessage(reason));
    } finally {
      setSavingProfile(false);
    }
  }

  function equivalenceBody(form: HTMLFormElement): EquivalenceIn {
    const values = new FormData(form);
    return {
      target_program_id: String(values.get("target_program_id")),
      source_diploma: String(values.get("source_diploma") ?? "").trim(),
      source_institution: String(values.get("source_institution") ?? "").trim(),
      source_country: String(values.get("source_country") ?? "Tunisie").trim(),
      requested_level: String(values.get("requested_level") ?? "").trim(),
    };
  }

  async function handlePreview() {
    const form = equivalenceForm.current;
    if (!accessToken || !form) return;
    if (!form.reportValidity()) return;
    setPreviewing(true);
    setError(null);
    try {
      setPreview(await previewEquivalence(equivalenceBody(form), accessToken));
    } catch (reason) {
      setError(getCandidateErrorMessage(reason));
    } finally {
      setPreviewing(false);
    }
  }

  async function handleEquivalence(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    const form = event.currentTarget;
    setSavingEquivalence(true);
    setError(null);
    setSuccess(null);
    try {
      const created = await createEquivalence(equivalenceBody(form), accessToken);
      setEquivalences((current) => [created, ...(current ?? [])]);
      setPreview(null);
      form.reset();
      setSuccess("Votre demande d’équivalence a été déposée.");
    } catch (reason) {
      setError(getCandidateErrorMessage(reason));
    } finally {
      setSavingEquivalence(false);
    }
  }

  if (!user) {
    return (
      <Alert variant="error" title="Profil indisponible">
        Les informations du compte candidat n’ont pas pu être récupérées.
      </Alert>
    );
  }

  const programLabel = new Map(programs.map((p) => [p.id, `${p.name} (${p.institution})`]));

  return (
    <div className="space-y-6">
      <CandidatePageHeader
        title="Mon profil"
        description="Compte, profil académique et demandes d’équivalence de diplôme."
      />

      {error && <ApiErrorAlert message={error} />}
      {success && (
        <Alert variant="success" title="Enregistré">
          {success}
        </Alert>
      )}

      <Card>
        <h2 className="text-lg font-bold text-navy-800">Informations du compte</h2>
        <dl className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-text-muted">Nom complet</dt>
            <dd className="mt-1 break-words font-medium text-navy-800">{user.full_name || "Non renseigné"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-text-muted">Adresse e-mail</dt>
            <dd className="mt-1 break-all font-medium text-navy-800">{user.email}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-text-muted">Type de compte</dt>
            <dd className="mt-1 font-medium text-navy-800">{roleLabels[user.role]}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase tracking-wide text-text-muted">Compte créé le</dt>
            <dd className="mt-1 font-medium text-navy-800">{formatCandidateDate(user.created_at)}</dd>
          </div>
        </dl>
      </Card>

      <Card>
        <h2 className="text-lg font-bold text-navy-800">Profil académique</h2>
        <p className="mt-1 text-sm text-text-muted">
          Ces informations aident les responsables académiques à étudier votre dossier.
        </p>
        {!profileLoaded ? (
          <div className="mt-4 h-40 animate-pulse rounded-lg bg-navy-50" />
        ) : (
          <form
            key={profile?.updated_at ?? "new"}
            onSubmit={handleProfile}
            className="mt-5 grid gap-4 md:grid-cols-3"
          >
            <Input label="Section du bac" name="bac_section" maxLength={100} defaultValue={profile?.bac_section ?? ""} />
            <Input label="Année du bac" name="bac_year" type="number" min={1970} max={2100} defaultValue={profile?.bac_year ?? ""} />
            <Input label="Moyenne du bac (/20)" name="bac_average" type="number" min={0} max={20} step="0.01" defaultValue={profile?.bac_average ?? ""} />
            <Input label="Diplôme le plus élevé" name="highest_diploma" maxLength={150} defaultValue={profile?.highest_diploma ?? ""} />
            <Input label="Établissement d’obtention" name="graduation_institution" maxLength={200} defaultValue={profile?.graduation_institution ?? ""} />
            <Input label="Année d’obtention" name="graduation_year" type="number" min={1970} max={2100} defaultValue={profile?.graduation_year ?? ""} />
            <Textarea label="Remarques" name="notes" maxLength={2000} className="md:col-span-3" defaultValue={profile?.notes ?? ""} />
            <div className="md:col-span-3">
              <Button type="submit" loading={savingProfile}>
                Enregistrer le profil
              </Button>
            </div>
          </form>
        )}
      </Card>

      <Card>
        <h2 className="text-lg font-bold text-navy-800">Rapport de compétences</h2>
        {competence ? (
          <div className="mt-4 space-y-3">
            <p className="text-sm text-navy-800">
              Score global : <span className="font-bold">{competence.overall}/100</span>
            </p>
            <ul className="space-y-2">
              {Object.entries(competence.scores).map(([key, value]) => (
                <li key={key} className="text-sm">
                  <div className="flex justify-between text-navy-800">
                    <span>{competenceLabels[key] ?? key}</span>
                    <span className="text-text-muted">
                      {value}/100 · {competence.levels[key]}
                    </span>
                  </div>
                  <div className="mt-1 h-2 rounded-full bg-navy-50">
                    <div className="h-2 rounded-full bg-turquoise-500" style={{ width: `${value}%` }} />
                  </div>
                </li>
              ))}
            </ul>
            {competence.strengths.length > 0 && (
              <p className="text-sm text-navy-700">
                <span className="font-semibold">Points forts :</span> {competence.strengths.join(", ")}
              </p>
            )}
            {competence.to_improve.length > 0 && (
              <p className="text-sm text-navy-700">
                <span className="font-semibold">À renforcer :</span> {competence.to_improve.join(", ")}
              </p>
            )}
            <p className="text-xs text-text-muted">{competence.disclaimer}</p>
          </div>
        ) : (
          <p className="mt-2 text-sm text-text-muted">
            Pas encore de rapport. Dans le{" "}
            <Link href="/chat" className="font-semibold text-turquoise-700 underline">
              chat d’orientation
            </Link>
            , écrivez « test de compétences » pour passer un court entretien et recevoir votre rapport.
          </p>
        )}
      </Card>

      <Card>
        <h2 className="text-lg font-bold text-navy-800">Demandes d’équivalence</h2>
        <p className="mt-1 text-sm text-text-muted">
          Une pré-analyse automatique et indicative est jointe à chaque demande ; la décision revient à la
          commission de l’établissement.
        </p>
        <form ref={equivalenceForm} onSubmit={handleEquivalence} className="mt-5 grid gap-4 md:grid-cols-2">
          <Select label="Formation visée" name="target_program_id" required defaultValue="">
            <option value="" disabled>
              Sélectionner une formation
            </option>
            {programs.map((program) => (
              <option key={program.id} value={program.id}>
                {program.name} — {program.institution}
              </option>
            ))}
          </Select>
          <Input label="Niveau demandé" name="requested_level" maxLength={50} required placeholder="ex. 2e année" />
          <Input label="Diplôme d’origine" name="source_diploma" minLength={2} maxLength={200} required />
          <Input label="Établissement d’origine" name="source_institution" minLength={2} maxLength={200} required />
          <Input label="Pays" name="source_country" maxLength={100} defaultValue="Tunisie" />
          <div className="flex flex-wrap items-end gap-3">
            <Button
              type="button"
              variant="secondary"
              loading={previewing}
              disabled={!programs.length}
              onClick={() => void handlePreview()}
            >
              Pré-analyser
            </Button>
            <Button type="submit" loading={savingEquivalence} disabled={!programs.length}>
              Déposer la demande
            </Button>
          </div>
        </form>
        {preview && <PreAnalysis analysis={preview} />}

        <div className="mt-6 space-y-3 border-t border-border pt-5">
          {equivalences === null ? null : equivalences.length === 0 ? (
            <p className="text-sm text-text-muted">Aucune demande déposée.</p>
          ) : (
            equivalences.map((item) => (
              <div key={item.id} className="rounded-lg border border-border p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-semibold text-navy-800">
                    {item.source_diploma} → {programLabel.get(item.target_program_id) ?? "Formation"}
                  </p>
                  <Badge variant={equivalenceVariant[item.status]}>
                    {equivalenceStatusLabels[item.status]}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-text-muted">
                  {item.source_institution} · {item.source_country} · déposée le{" "}
                  {formatCandidateDate(item.created_at)}
                </p>
                {item.pre_analysis && <PreAnalysis analysis={item.pre_analysis} />}
                {item.decision_notes && (
                  <p className="mt-2 whitespace-pre-wrap text-sm text-navy-800">{item.decision_notes}</p>
                )}
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
}
