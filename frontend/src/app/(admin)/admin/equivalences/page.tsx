"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Scale } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { PreAnalysis } from "@/components/candidate/PreAnalysis";
import { useCampus } from "@/components/providers/CampusProvider";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select, Textarea } from "@/components/ui/Input";
import { getEquivalences, reviewEquivalence } from "@/lib/api/campus";
import { getPrograms } from "@/lib/api/programs";
import { equivalenceStatusLabels, equivalenceVariant } from "@/lib/candidate";
import { can } from "@/lib/roles";
import type { EquivalenceOut, EquivalenceStatus, ProgramOut } from "@/lib/types";

export default function StaffEquivalencesPage() {
  const { accessToken, user } = useCampus();
  const role = user?.role ?? "candidat";
  const [items, setItems] = useState<EquivalenceOut[] | null>(null);
  const [programs, setPrograms] = useState<ProgramOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!accessToken) throw new Error("La session est absente. Reconnectez-vous.");
    const [equivalences, catalog] = await Promise.all([
      getEquivalences(accessToken),
      getPrograms({ include_inactive: can.viewInactivePrograms(role), limit: 200 }, accessToken),
    ]);
    return { equivalences, catalog };
  }, [accessToken, role]);

  useEffect(() => {
    let active = true;
    load()
      .then(({ equivalences, catalog }) => {
        if (!active) return;
        setItems(equivalences);
        setPrograms(catalog);
      })
      .catch((reason: unknown) =>
        active && setError(reason instanceof Error ? reason.message : "Chargement impossible."),
      );
    return () => {
      active = false;
    };
  }, [load]);

  const programName = useMemo(
    () => new Map(programs.map((program) => [program.id, `${program.name} (${program.institution})`])),
    [programs],
  );

  async function handleReview(event: FormEvent<HTMLFormElement>, item: EquivalenceOut) {
    event.preventDefault();
    if (!accessToken) return;
    const values = new FormData(event.currentTarget);
    setBusyId(item.id);
    setError(null);
    try {
      const updated = await reviewEquivalence(
        item.id,
        {
          status: String(values.get("status")) as EquivalenceStatus,
          decision_notes: String(values.get("decision_notes") ?? ""),
        },
        accessToken,
      );
      setItems((current) => current?.map((entry) => (entry.id === updated.id ? updated : entry)) ?? null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Décision impossible.");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="animate-fade-in">
      <AdminPageHeader
        title="Demandes d’équivalence"
        description="Demandes déposées par les candidats, filtrées par le Backend selon votre établissement."
        icon={Scale}
      />
      {error && (
        <Alert variant="error" title="Action impossible" className="mb-5">
          {error}
        </Alert>
      )}
      {items === null && !error && <Card className="h-32 animate-pulse bg-navy-50" />}
      {items?.length === 0 && (
        <Card>
          <p className="text-center text-sm text-text-muted">Aucune demande d’équivalence.</p>
        </Card>
      )}
      <div className="space-y-4">
        {items?.map((item) => (
          <Card key={item.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-bold text-navy-800">{item.source_diploma}</h2>
                <p className="text-sm text-text-muted">
                  {item.source_institution} · {item.source_country} — niveau demandé : {item.requested_level}
                </p>
                <p className="mt-1 text-sm text-navy-700">
                  Formation visée : {programName.get(item.target_program_id) ?? item.target_program_id}
                </p>
              </div>
              <Badge variant={equivalenceVariant[item.status]}>{equivalenceStatusLabels[item.status]}</Badge>
            </div>
            {item.pre_analysis && <PreAnalysis analysis={item.pre_analysis} />}
            {item.decision_notes && (
              <p className="mt-3 whitespace-pre-wrap text-sm text-navy-800">{item.decision_notes}</p>
            )}
            {can.reviewEquivalences(role) && (
              <form
                onSubmit={(event) => void handleReview(event, item)}
                className="mt-4 grid gap-3 border-t border-border pt-4 md:grid-cols-[12rem_1fr_auto] md:items-end"
              >
                <Select label="Décision" name="status" defaultValue={item.status}>
                  {Object.entries(equivalenceStatusLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </Select>
                <Textarea
                  label="Motif"
                  name="decision_notes"
                  rows={2}
                  maxLength={1000}
                  defaultValue={item.decision_notes}
                />
                <Button type="submit" loading={busyId === item.id}>
                  Enregistrer
                </Button>
              </form>
            )}
          </Card>
        ))}
      </div>
    </div>
  );
}
