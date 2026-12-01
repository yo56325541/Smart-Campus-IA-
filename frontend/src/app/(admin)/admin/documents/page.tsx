"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Database, RefreshCw, Upload } from "lucide-react";
import { AdminPageHeader } from "@/components/admin/AdminPageHeader";
import { useCampus } from "@/components/providers/CampusProvider";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";
import {
  deleteOfficialDocument,
  getOfficialDocuments,
  getVectorSyncStatus,
  runVectorSync,
  setOfficialDocumentPublished,
  uploadOfficialDocument,
} from "@/lib/api/campus";
import type { OfficialDocumentOut, VectorSyncStatusOut } from "@/lib/types";

function message(reason: unknown, fallback: string) {
  return reason instanceof Error ? reason.message : fallback;
}

/** Documents officiels du RAG : dépôt, extraction, publication et état de la base vectorielle (SA-40 à SA-50). */
export default function OfficialDocumentsPage() {
  const { accessToken, user } = useCampus();
  const isAdmin = user?.role === "admin";
  const [docs, setDocs] = useState<OfficialDocumentOut[] | null>(null);
  const [index, setIndex] = useState<VectorSyncStatusOut | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState("");

  const refresh = useCallback(async () => {
    if (!accessToken) return;
    const [list, status] = await Promise.all([
      getOfficialDocuments(accessToken, true),
      isAdmin ? getVectorSyncStatus(accessToken) : Promise.resolve(null),
    ]);
    setDocs(list);
    setIndex(status);
  }, [accessToken, isAdmin]);

  useEffect(() => {
    let active = true;
    if (!accessToken) return;
    Promise.all([
      getOfficialDocuments(accessToken, true),
      isAdmin ? getVectorSyncStatus(accessToken) : Promise.resolve(null),
    ])
      .then(([list, status]) => {
        if (!active) return;
        setDocs(list);
        setIndex(status);
      })
      .catch((reason: unknown) => active && setError(message(reason, "Chargement impossible.")));
    return () => {
      active = false;
    };
  }, [accessToken, isAdmin]);

  async function act(key: string, action: () => Promise<unknown>, done: string) {
    setBusy(key);
    setError(null);
    setNotice(null);
    try {
      await action();
      // L'indexation se fait juste après la réponse : on relit l'état un instant plus tard
      await new Promise((resolve) => setTimeout(resolve, 600));
      await refresh();
      setNotice(done);
    } catch (reason) {
      setError(message(reason, "Action impossible."));
    } finally {
      setBusy(null);
    }
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!accessToken) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    await act("upload", () => uploadOfficialDocument(data, accessToken), "Document déposé, texte extrait et indexé.");
    form.reset();
  }

  const shown = (docs ?? []).filter((doc) => {
    const q = filter.trim().toLowerCase();
    return !q || doc.slug.includes(q) || doc.title.toLowerCase().includes(q);
  });

  return (
    <div className="animate-fade-in space-y-5">
      <AdminPageHeader
        title="Documents officiels"
        description="Fiches utilisées par le chatbot (RAG) : dépôt, extraction du texte, publication et indexation vectorielle."
        icon={Database}
      />
      {error && (
        <Alert variant="error" title="Action impossible">
          {error}
        </Alert>
      )}
      {notice && <Alert variant="success">{notice}</Alert>}

      {index && (
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="font-bold text-navy-800">Base vectorielle</h2>
              <p className="mt-1 text-sm text-text-muted">
                Modèle d’embeddings : <code>{index.embedding_model}</code>
              </p>
            </div>
            <Button
              size="sm"
              variant="secondary"
              loading={busy === "sync"}
              leftIcon={<RefreshCw className="h-4 w-4" />}
              onClick={() =>
                accessToken &&
                void act("sync", () => runVectorSync(accessToken), "Synchronisation terminée.")
              }
            >
              Synchroniser maintenant
            </Button>
          </div>
          <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-5">
            {[
              ["Documents", index.documents],
              ["Publiés", index.published],
              ["Indexés", index.indexed],
              ["Extraits (chunks)", index.chunks],
              ["Changements en attente", index.pending_changes.length],
            ].map(([label, value]) => (
              <div key={label} className="rounded-lg bg-bg p-3">
                <dt className="text-xs text-text-muted">{label}</dt>
                <dd className="text-lg font-bold text-navy-800">{value}</dd>
              </div>
            ))}
          </dl>
          {Object.keys(index.tasks).length > 0 && (
            <p className="mt-3 text-xs text-text-muted">
              Tâches :{" "}
              {Object.entries(index.tasks)
                .map(([status, count]) => `${status} ${count}`)
                .join(" · ")}
            </p>
          )}
        </Card>
      )}

      {isAdmin && (
        <Card>
          <h2 className="flex items-center gap-2 font-bold text-navy-800">
            <Upload className="h-4 w-4 text-turquoise-700" /> Déposer un document
          </h2>
          <p className="mt-1 text-sm text-text-muted">
            PDF, DOCX, HTML, TXT ou Markdown. Un identifiant existant crée une nouvelle version.
          </p>
          <form onSubmit={(event) => void handleUpload(event)} className="mt-4 grid gap-3 md:grid-cols-3">
            <Input
              label="Identifiant"
              name="slug"
              required
              pattern="[a-z0-9][a-z0-9-]{1,148}[a-z0-9]"
              placeholder="licence-exemple-iit"
            />
            <Input label="Titre" name="title" required minLength={2} maxLength={300} />
            <Select label="Établissement" name="institution" defaultValue="IIT">
              <option value="IIT">IIT</option>
              <option value="ISB">ISB</option>
            </Select>
            <Input label="Source (URL)" name="source_url" maxLength={500} placeholder="https://…" />
            <Select label="Vérification" name="verification_status" defaultValue="non_verifie">
              <option value="non_verifie">Non vérifié</option>
              <option value="verifie">Vérifié par l’administration</option>
            </Select>
            <label className="flex flex-col gap-1.5 text-sm font-medium text-navy-800">
              Fichier
              <input
                type="file"
                name="file"
                required
                accept=".pdf,.docx,.html,.htm,.txt,.md"
                className="min-h-10 rounded-lg border border-border bg-white px-3 py-2 text-sm"
              />
            </label>
            <div className="md:col-span-3">
              <Button type="submit" loading={busy === "upload"}>
                Déposer et indexer
              </Button>
            </div>
          </form>
        </Card>
      )}

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-bold text-navy-800">Documents ({docs?.length ?? "…"})</h2>
          <input
            type="search"
            value={filter}
            onChange={(event) => setFilter(event.target.value)}
            placeholder="Filtrer…"
            aria-label="Filtrer les documents"
            className="min-h-10 rounded-lg border border-border px-3 text-sm"
          />
        </div>
        {docs === null && !error && <div className="mt-4 h-24 animate-pulse rounded-lg bg-navy-50" />}
        <ul className="mt-4 divide-y divide-border">
          {shown.map((doc) => (
            <li key={doc.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="min-w-0 flex-1">
                <p className="truncate font-semibold text-navy-800">{doc.title || doc.slug}</p>
                <p className="truncate text-xs text-text-muted">
                  [{doc.slug}] · {doc.institution || "—"} · v{doc.version}
                  {doc.original_filename && ` · ${doc.original_filename}`}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {doc.deleted_at ? (
                  <Badge variant="danger" size="sm">Supprimé</Badge>
                ) : (
                  <Badge variant={doc.is_published ? "success" : "warning"} size="sm">
                    {doc.is_published ? "Publié" : "Brouillon"}
                  </Badge>
                )}
                <Badge variant={doc.is_indexed ? "info" : "warning"} size="sm">
                  {doc.is_indexed ? "Indexé" : doc.is_published && !doc.deleted_at ? "À indexer" : "Hors index"}
                </Badge>
                <Badge variant={doc.verification_status === "verifie" ? "success" : "default"} size="sm">
                  {doc.verification_status === "verifie" ? "Vérifié" : "Non vérifié"}
                </Badge>
                {isAdmin && !doc.deleted_at && accessToken && (
                  <>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={busy !== null}
                      onClick={() =>
                        void act(
                          doc.slug,
                          () => setOfficialDocumentPublished(doc.slug, !doc.is_published, accessToken),
                          doc.is_published ? "Document retiré du chatbot." : "Document publié.",
                        )
                      }
                    >
                      {doc.is_published ? "Dépublier" : "Publier"}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={busy !== null}
                      onClick={() => {
                        if (window.confirm(`Supprimer « ${doc.title || doc.slug} » du chatbot ?`)) {
                          void act(doc.slug, () => deleteOfficialDocument(doc.slug, accessToken), "Document supprimé.");
                        }
                      }}
                    >
                      Supprimer
                    </Button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
