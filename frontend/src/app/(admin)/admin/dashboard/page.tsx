"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, BarChart3, LayoutDashboard } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { useCampus } from "@/components/providers/CampusProvider";
import { Alert } from "@/components/ui/Alert";
import { Badge, statusLabels } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Select } from "@/components/ui/Input";
import { decisionLabels, interviewStatusLabels } from "@/components/applications/ApplicationPanels";
import { getDashboardStats } from "@/lib/api/campus";
import { can, roleInstitution, roleLabels } from "@/lib/roles";
import type {
  ApplicationStatus,
  DashboardStatsOut,
  Institution,
  InterviewStatus,
  JuryDecision,
} from "@/lib/types";

function StatTile({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card accentTop>
      <p className="text-sm text-text-muted">{label}</p>
      <p className="mt-2 text-3xl font-bold text-navy-800">{value}</p>
      {hint && <p className="mt-1 text-xs text-text-muted">{hint}</p>}
    </Card>
  );
}

function Breakdown({
  title,
  data,
  labels,
}: {
  title: string;
  data: Record<string, number>;
  labels: Record<string, string>;
}) {
  const total = Object.values(data).reduce((sum, value) => sum + value, 0);
  return (
    <Card>
      <h2 className="text-base font-bold text-navy-800">{title}</h2>
      <ul className="mt-4 space-y-3">
        {Object.entries(data).map(([key, value]) => (
          <li key={key}>
            <div className="flex justify-between text-sm">
              <span className="text-navy-700">{labels[key] ?? key}</span>
              <span className="font-semibold text-navy-800">{value}</span>
            </div>
            <div className="mt-1 h-2 rounded-full bg-navy-50">
              <div
                className="h-2 rounded-full bg-turquoise-500"
                style={{ width: `${total ? (value / total) * 100 : 0}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const quickLinks: { label: string; href: string; show: (role: Parameters<typeof can.viewStats>[0]) => boolean }[] = [
  { label: "Examiner les candidatures", href: "/admin/candidatures", show: () => true },
  { label: "Traiter les équivalences", href: "/admin/equivalences", show: can.reviewEquivalences },
  { label: "Gérer le catalogue", href: "/admin/programmes", show: can.viewInactivePrograms },
  { label: "Gérer les utilisateurs", href: "/admin/utilisateurs", show: can.manageUsers },
];

export default function StaffDashboardPage() {
  const { accessToken, user } = useCampus();
  const role = user?.role ?? "candidat";
  const forcedInstitution = roleInstitution(role);
  const [institution, setInstitution] = useState<Institution | "">("");
  const [stats, setStats] = useState<DashboardStatsOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchStats = useCallback(async () => {
    if (!accessToken) throw new Error("La session est absente. Reconnectez-vous.");
    return getDashboardStats(accessToken, institution || undefined);
  }, [accessToken, institution]);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setStats(await fetchStats());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Chargement impossible.");
    } finally {
      setLoading(false);
    }
  }, [fetchStats]);

  useEffect(() => {
    let active = true;
    void fetchStats()
      .then((result) => active && setStats(result))
      .catch((reason: unknown) =>
        active && setError(reason instanceof Error ? reason.message : "Chargement impossible."),
      )
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [fetchStats]);

  const funnel = stats?.funnel;

  return (
    <div className="animate-fade-in">
      <AdminPageHeader
        title={`Bonjour${user?.full_name ? `, ${user.full_name}` : ""}`}
        description={`Tableau de bord ${roleLabels[role]} — indicateurs calculés par le Backend${
          forcedInstitution ? ` pour l’${forcedInstitution}` : ""
        }.`}
        icon={LayoutDashboard}
      />

      {!forcedInstitution && (
        <div className="mb-6 max-w-xs">
          <Select
            label="Périmètre"
            value={institution}
            onChange={(event) => {
              setLoading(true);
              setInstitution(event.target.value as Institution | "");
            }}
          >
            <option value="">Global (IIT + ISB)</option>
            <option value="IIT">IIT</option>
            <option value="ISB">ISB</option>
          </Select>
        </div>
      )}

      {error && (
        <Alert variant="error" title="Chargement impossible" className="mb-6">
          <p>{error}</p>
          <Button className="mt-3" size="sm" onClick={() => void reload()}>
            Réessayer
          </Button>
        </Alert>
      )}

      {loading && !stats && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <Card key={index} className="h-28 animate-pulse bg-navy-50" />
          ))}
        </div>
      )}

      {stats && funnel && (
        <div className={loading ? "opacity-60 transition-opacity" : undefined}>
          <div className="mb-3 flex items-center gap-2">
            <Badge variant="secondary">Périmètre : {stats.scope}</Badge>
          </div>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatTile label="Sessions visiteurs" value={funnel.visitors_sessions} />
            <StatTile label="Conversations" value={funnel.conversations} hint={`${stats.total_messages} messages`} />
            <StatTile
              label="Préinscriptions soumises"
              value={funnel.preinscriptions_submitted}
              hint={`${funnel.conversion_rate_preinscription_pct} % des visiteurs`}
            />
            <StatTile
              label="Inscriptions acceptées"
              value={funnel.inscriptions_accepted}
              hint={`${funnel.conversion_rate_inscription_pct} % des préinscriptions`}
            />
            <StatTile label="Entretiens programmés" value={funnel.interviews_scheduled} />
            <StatTile
              label="Entretiens réalisés"
              value={funnel.interviews_completed}
              hint={`${funnel.conversion_rate_interview_pct} % des préinscriptions`}
            />
            <StatTile label="Dossiers en brouillon" value={stats.pending_or_abandoned_dossiers_count} hint="En attente ou abandonnés" />
            <StatTile label="Comptes utilisateurs" value={stats.total_users} />
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-3">
            <Breakdown
              title="Candidatures par statut"
              data={stats.applications_by_status}
              labels={statusLabels as Record<ApplicationStatus, string>}
            />
            <Breakdown
              title="Entretiens par statut"
              data={stats.interviews_by_status}
              labels={interviewStatusLabels as Record<InterviewStatus, string>}
            />
            <Breakdown
              title="Décisions du jury"
              data={stats.decisions_by_type}
              labels={decisionLabels as Record<JuryDecision, string>}
            />
          </div>

          <div className="mb-6 grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="flex items-center gap-2 text-base font-bold text-navy-800">
                <BarChart3 className="h-5 w-5 text-turquoise-700" /> Comparatif IIT / ISB
              </h2>
              <table className="mt-4 w-full text-left text-sm">
                <thead className="text-xs uppercase text-text-muted">
                  <tr>
                    <th className="py-2">Établissement</th>
                    <th className="py-2 text-right">Formations</th>
                    <th className="py-2 text-right">Dossiers</th>
                    <th className="py-2 text-right">Soumis</th>
                    <th className="py-2 text-right">Acceptés</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {Object.entries(stats.comparative_iit_vs_isb).map(([key, value]) => (
                    <tr key={key}>
                      <td className="py-2 font-semibold text-navy-800">{key}</td>
                      <td className="py-2 text-right">{value.total_programs}</td>
                      <td className="py-2 text-right">{value.total_applications}</td>
                      <td className="py-2 text-right">{value.submitted_applications}</td>
                      <td className="py-2 text-right">{value.accepted_applications}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
            <Card>
              <h2 className="text-base font-bold text-navy-800">Formations les plus demandées</h2>
              {stats.most_demanded_programs.length === 0 ? (
                <p className="mt-4 text-sm text-text-muted">Aucune formation.</p>
              ) : (
                <ol className="mt-4 space-y-2 text-sm">
                  {stats.most_demanded_programs.map((program) => (
                    <li key={program.program_id} className="flex justify-between gap-3">
                      <span className="truncate text-navy-800">
                        {program.name}{" "}
                        <span className="text-xs text-text-muted">
                          {program.institution} · {program.level}
                        </span>
                      </span>
                      <span className="font-semibold text-navy-800">{program.applications_count}</span>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>
        </div>
      )}

      <Card>
        <h2 className="text-lg font-bold text-navy-800">Accès rapide</h2>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {quickLinks
            .filter((item) => item.show(role))
            .map(({ label, href }) => (
              <Link
                key={href}
                href={href}
                className="flex min-h-12 items-center justify-between rounded-lg border border-border px-4 py-3 text-sm font-semibold text-navy-800 transition-colors hover:border-turquoise-300 hover:bg-turquoise-50"
              >
                {label}
                <ArrowRight className="h-4 w-4 text-turquoise-700" aria-hidden="true" />
              </Link>
            ))}
        </div>
      </Card>
    </div>
  );
}
