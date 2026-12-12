"use client";

import { useEffect, useState, type FormEvent } from "react";
import { CalendarPlus } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { useCampus } from "@/components/providers/CampusProvider";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import { API_BASE_URL, CampusApiError } from "@/lib/api/campus";
import type { InterviewSlotOut } from "@/lib/types";

async function api<T>(path: string, accessToken: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(new URL(path, API_BASE_URL), {
    ...init,
    headers: { Authorization: `Bearer ${accessToken}`, "Content-Type": "application/json" },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: string };
    throw new CampusApiError(typeof body.detail === "string" ? body.detail : "Action impossible.", response.status);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

function formatDate(value: string) {
  return new Date(value).toLocaleString("fr-FR", { dateStyle: "full", timeStyle: "short" });
}

/** Créneaux d'entretien réservables par les candidats (SA-73). */
export default function InterviewSlotsPage() {
  const { accessToken } = useCampus();
  const [slots, setSlots] = useState<InterviewSlotOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!accessToken) return;
    let active = true;
    api<InterviewSlotOut[]>("/interview-slots?include_booked=true", accessToken)
      .then((list) => active && setSlots(list))
      .catch((reason: unknown) => active && setError(reason instanceof Error ? reason.message : "Erreur."));
    return () => {
      active = false;
    };
  }, [accessToken]);

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    const form = event.currentTarget;
    const values = new FormData(form);
    const first = new Date(String(values.get("starts_at")));
    const count = Number(values.get("count") ?? 1);
    const duration = Number(values.get("duration_minutes") ?? 30);
    const institution = String(values.get("institution") ?? "");
    const body = {
      slots: Array.from({ length: count }, (_, i) => ({
        starts_at: new Date(first.getTime() + i * duration * 60_000).toISOString(),
        duration_minutes: duration,
        interview_type: String(values.get("interview_type")),
        location_or_link: String(values.get("location_or_link") ?? "").trim(),
        institution: institution || null,
      })),
    };
    setBusy(true);
    setError(null);
    try {
      const created = await api<InterviewSlotOut[]>("/interview-slots", accessToken, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setSlots((current) =>
        [...(current ?? []), ...created].sort((a, b) => a.starts_at.localeCompare(b.starts_at)),
      );
      form.reset();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Création impossible.");
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete(slot: InterviewSlotOut) {
    if (!accessToken) return;
    setError(null);
    try {
      await api<void>(`/interview-slots/${slot.id}`, accessToken, { method: "DELETE" });
      setSlots((current) => current?.filter((item) => item.id !== slot.id) ?? null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Suppression impossible.");
    }
  }

  return (
    <div className="animate-fade-in space-y-5">
      <AdminPageHeader
        title="Créneaux d’entretien"
        description="Ouvrez des créneaux : les candidats dont le dossier est soumis les réservent eux-mêmes."
        icon={CalendarPlus}
      />
      {error && (
        <Alert variant="error" title="Action impossible">
          {error}
        </Alert>
      )}
      <Card>
        <form onSubmit={(event) => void handleCreate(event)} className="grid gap-3 md:grid-cols-3">
          <Input label="Premier créneau" name="starts_at" type="datetime-local" required />
          <Input label="Durée (minutes)" name="duration_minutes" type="number" min={10} max={180} defaultValue={30} />
          <Input label="Nombre de créneaux consécutifs" name="count" type="number" min={1} max={20} defaultValue={1} />
          <Select label="Modalité" name="interview_type" defaultValue="en_ligne">
            <option value="en_ligne">En ligne</option>
            <option value="presentiel">Sur place</option>
          </Select>
          <Input label="Lieu ou lien" name="location_or_link" maxLength={300} />
          <Select label="Établissement" name="institution" defaultValue="">
            <option value="">Tous</option>
            <option value="IIT">IIT</option>
            <option value="ISB">ISB</option>
          </Select>
          <div className="md:col-span-3">
            <Button type="submit" loading={busy}>
              Ouvrir les créneaux
            </Button>
          </div>
        </form>
      </Card>
      <Card>
        <h2 className="font-bold text-navy-800">Créneaux ({slots?.length ?? "…"})</h2>
        {slots?.length === 0 && <p className="mt-3 text-sm text-text-muted">Aucun créneau ouvert.</p>}
        <ul className="mt-3 divide-y divide-border">
          {slots?.map((slot) => (
            <li key={slot.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
              <span className="text-navy-800">
                {formatDate(slot.starts_at)} · {slot.duration_minutes} min ·{" "}
                {slot.interview_type === "en_ligne" ? "en ligne" : "sur place"}
                {slot.institution && ` · ${slot.institution}`}
              </span>
              <span className="flex items-center gap-2">
                <Badge variant={slot.booked_application_id ? "success" : "default"} size="sm">
                  {slot.booked_application_id ? "Réservé" : "Libre"}
                </Badge>
                {!slot.booked_application_id && (
                  <Button size="sm" variant="ghost" onClick={() => void handleDelete(slot)}>
                    Supprimer
                  </Button>
                )}
              </span>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
