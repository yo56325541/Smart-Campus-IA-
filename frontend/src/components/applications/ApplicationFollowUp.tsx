"use client";

import { useEffect, useState } from "react";
import { BellRing, History } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { getApplicationHistory, getMyNotifications } from "@/lib/api/campus";
import type { NotificationOut, StatusHistoryOut } from "@/lib/types";

const statusLabels: Record<string, string> = {
  draft: "Brouillon",
  submitted: "Soumise",
  under_review: "En cours d’examen",
  accepted: "Acceptée",
  rejected: "Refusée",
};

const kindLabels: Record<string, string> = {
  confirmation_rdv: "Confirmation d’entretien",
  rappel_rdv: "Rappel d’entretien",
  annulation_rdv: "Annulation d’entretien",
  statut: "Statut du dossier",
};

function formatDate(value: string) {
  return new Date(value).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" });
}

/** Suivi du dossier (SA-68) : historique des statuts et messages reçus (confirmation, rappel, annulation). */
export function ApplicationFollowUp({
  applicationId,
  accessToken,
  showMessages,
}: {
  applicationId: string;
  accessToken: string;
  /** Messages reçus : visibles par le candidat uniquement. */
  showMessages: boolean;
}) {
  const [history, setHistory] = useState<StatusHistoryOut[] | null>(null);
  const [messages, setMessages] = useState<NotificationOut[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      getApplicationHistory(applicationId, accessToken),
      showMessages ? getMyNotifications(accessToken) : Promise.resolve([] as NotificationOut[]),
    ])
      .then(([items, inbox]) => {
        if (!active) return;
        setHistory(items);
        setMessages(inbox.filter((item) => item.application_id === applicationId));
      })
      .catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Suivi indisponible.");
      });
    return () => {
      active = false;
    };
  }, [accessToken, applicationId, showMessages]);

  return (
    <Card>
      <h2 className="flex items-center gap-2 text-lg font-bold text-navy-800">
        <History className="h-5 w-5 text-turquoise-700" aria-hidden="true" />
        Suivi du dossier
      </h2>
      {error && <p className="mt-3 text-sm text-red-700">{error}</p>}
      {history === null && !error && <div className="mt-4 h-12 animate-pulse rounded-lg bg-navy-50" />}
      {history && history.length > 0 && (
        <ol className="mt-4 space-y-2 border-l-2 border-turquoise-200 pl-4">
          {history.map((item) => (
            <li key={item.id} className="text-sm">
              <span className="font-semibold text-navy-800">
                {statusLabels[item.new_status] ?? item.new_status}
              </span>
              <span className="text-text-muted"> · {formatDate(item.created_at)}</span>
              {item.comment && <p className="text-navy-700">{item.comment}</p>}
            </li>
          ))}
        </ol>
      )}
      {showMessages && messages && messages.length > 0 && (
        <div className="mt-5 border-t border-border pt-4">
          <h3 className="flex items-center gap-2 text-sm font-bold text-navy-800">
            <BellRing className="h-4 w-4 text-turquoise-700" aria-hidden="true" />
            Messages reçus
          </h3>
          <ul className="mt-3 space-y-3">
            {messages.map((message) => (
              <li key={message.id} className="rounded-lg bg-bg p-3 text-sm">
                <p className="font-semibold text-navy-800">
                  {kindLabels[message.kind] ?? message.kind} — {message.subject}
                </p>
                <p className="text-xs text-text-muted">
                  {message.sent_at ? `Envoyé le ${formatDate(message.sent_at)}` : "Programmé"}
                  {message.channel === "demo" && " · mode démonstration (aucun e-mail réel)"}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-navy-700">{message.body}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}
