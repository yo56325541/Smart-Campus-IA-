"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  Bot,
  Clock3,
  LockKeyhole,
  MessageSquare,
  Plus,
  Send,
  UserPlus,
  UserRound,
} from "lucide-react";
import { useCampus } from "@/components/providers/CampusProvider";
import {
  CampusApiError,
  createConversation,
  getConversation,
  getConversations,
  getMessages,
  sendMessageStream,
  startOrientation,
} from "@/lib/api/campus";
import MessageMarkdown from "@/components/chat/MessageMarkdown";
import type { ConversationOut, MessageOut } from "@/lib/types";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { CenteredSpinner } from "@/components/ui/Spinner";

const PAGE_SIZE = 50;

function getErrorMessage(error: unknown) {
  if (error instanceof Error) return error.message;
  return "Une erreur inattendue est survenue. Réessayez.";
}

function formatConversationDate(value: string) {
  return value.slice(0, 10);
}

export default function ChatExperience() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const conversationId = searchParams.get("conversation");
  const {
    ready,
    startupError,
    sessionToken,
    sessionInfo,
    accessToken: rawAccessToken,
    user: rawUser,
    sessionConflict,
    ensureSession,
  } = useCampus();
  // Seuls les candidats possèdent des conversations rattachées à leur compte.
  // Le personnel (admin, direction, responsables) utilise le chat en mode visiteur.
  const user = rawUser?.role === "candidat" ? rawUser : null;
  const accessToken = user ? rawAccessToken : null;
  // Mode étudiant (candidat connecté) : entretien d'orientation ; sinon mode visiteur.
  const isStudent = Boolean(user);

  const [conversations, setConversations] = useState<ConversationOut[]>([]);
  const [listScope, setListScope] = useState<string | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [activeConversation, setActiveConversation] =
    useState<ConversationOut | null>(null);
  const [activeDetailKey, setActiveDetailKey] = useState<string | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailErrorKey, setDetailErrorKey] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageOut[]>([]);
  const [messagesKey, setMessagesKey] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [inaccessibleNotice, setInaccessibleNotice] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const returnTo = useMemo(
    () =>
      conversationId
        ? `/chat?conversation=${encodeURIComponent(conversationId)}`
        : "/chat",
    [conversationId],
  );
  const loginHref = `/login?returnTo=${encodeURIComponent(returnTo)}`;
  const registerHref = `/register?returnTo=${encodeURIComponent(returnTo)}`;

  const signInRequired = Boolean(sessionInfo?.linked && !user);
  const isSessionBlocked = signInRequired || sessionConflict;
  const conversationScope = user
    ? `user:${user.id}`
    : sessionToken
      ? `session:${sessionToken}`
      : null;
  const listQueryKey = `${conversationScope ?? ""}:${Boolean(accessToken)}`;
  const displayedConversations = !isSessionBlocked && listScope === listQueryKey
    ? conversations
    : [];
  const displayedActiveConversation =
    !isSessionBlocked &&
    activeDetailKey === `${conversationScope}:${conversationId}` &&
    activeConversation?.id === conversationId
      ? activeConversation
      : null;
  const displayedDetailError =
    conversationId &&
    !isSessionBlocked &&
    detailErrorKey === `${conversationScope}:${conversationId}`
      ? detailError
      : null;
  const displayedDetailLoading =
    Boolean(conversationId) &&
    !isSessionBlocked &&
    !displayedActiveConversation &&
    !displayedDetailError &&
    ready &&
    Boolean(sessionToken);
  const displayedListLoading =
    !isSessionBlocked &&
    (!ready ||
      (Boolean(sessionToken) &&
        listScope !== listQueryKey));
  const displayedListError =
    !isSessionBlocked && listScope === listQueryKey ? listError : null;

  useEffect(() => {
    if (!ready || !sessionToken || isSessionBlocked) return;

    const requestScope = listQueryKey;
    let active = true;

    getConversations(sessionToken, accessToken ?? undefined, 0, PAGE_SIZE)
      .then((result) => {
        if (!active) return;
        setConversations(result);
        setListScope(requestScope);
        setListError(null);
        setHasMore(result.length === PAGE_SIZE);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setListScope(requestScope);
        setListError(getErrorMessage(error));
        setHasMore(false);
      });

    return () => {
      active = false;
    };
  }, [
    accessToken,
    isSessionBlocked,
    listQueryKey,
    ready,
    sessionToken,
  ]);

  useEffect(() => {
    if (!conversationId || !ready || !sessionToken || isSessionBlocked) return;

    const requestKey = `${conversationScope}:${conversationId}`;
    let active = true;

    // Mode étudiant : le Backend pose d'abord la question d'orientation en attente (idempotent),
    // puis l'historique est relu, qu'elle vienne de cet appel ou d'un appel concurrent.
    const orientationReady = isStudent
      ? startOrientation(conversationId, sessionToken, accessToken ?? undefined).catch(
          () => null, // l'entretien reprendra au prochain message : la conversation reste utilisable
        )
      : Promise.resolve(null);

    Promise.all([
      getConversation(conversationId, sessionToken, accessToken ?? undefined),
      orientationReady.then(() =>
        getMessages(conversationId, sessionToken, accessToken ?? undefined),
      ),
    ])
      .then(([conversation, history]) => {
        if (!active) return;
        setMessages(history);
        setMessagesKey(requestKey);
        setActiveConversation(conversation);
        setActiveDetailKey(requestKey);
        setDetailError(null);
        setDetailErrorKey(null);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setActiveConversation(null);
        setActiveDetailKey(null);
        if (error instanceof CampusApiError && error.status === 404) {
          // Lien vers une conversation d'une autre session ou d'un compte : retour à un chat vierge,
          // avec une simple information (aucune conversation d'un tiers n'est jamais affichée).
          setInaccessibleNotice(conversationId);
          router.replace("/chat");
          return;
        }
        setDetailErrorKey(requestKey);
        setDetailError(getErrorMessage(error));
      });
    return () => {
      active = false;
    };
  }, [
    accessToken,
    conversationScope,
    conversationId,
    isSessionBlocked,
    isStudent,
    ready,
    router,
    sessionToken,
  ]);

  const handleCreateConversation = useCallback(async () => {
    setCreating(true);
    setCreateError(null);
    try {
      const token = await ensureSession();
      const conversation = await createConversation(
        "Nouvelle conversation",
        token,
        accessToken ?? undefined,
      );
      setConversations((current) => [
        conversation,
        ...current.filter((item) => item.id !== conversation.id),
      ]);
      const ownerScope = user ? `user:${user.id}` : `session:${token}`;
      setListScope(`${ownerScope}:${Boolean(accessToken)}`);
      router.push(`/chat?conversation=${encodeURIComponent(conversation.id)}`);
    } catch (error) {
      setCreateError(getErrorMessage(error));
    } finally {
      setCreating(false);
    }
  }, [accessToken, ensureSession, router, user]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
  }, [messages, sending]);

  async function handleSend(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || sending) return;
    setSending(true);
    setSendError(null);
    try {
      const token = await ensureSession();
      // Conversation de l'URL inaccessible (ex. appartient à un compte après déconnexion) :
      // le message démarre une nouvelle conversation au lieu d'échouer.
      let targetId = displayedDetailError ? null : conversationId;
      if (!targetId) {
        const conversation = await createConversation(
          "",
          token,
          accessToken ?? undefined,
        );
        targetId = conversation.id;
        const ownerScope = user ? `user:${user.id}` : `session:${token}`;
        // Mode étudiant : la conversation s'ouvre sur la première question d'orientation.
        const opening = user
          ? await getMessages(conversation.id, token, accessToken ?? undefined).catch(() => [])
          : [];
        setConversations((current) => [conversation, ...current]);
        setActiveConversation(conversation);
        setActiveDetailKey(`${ownerScope}:${conversation.id}`);
        setMessagesKey(`${ownerScope}:${conversation.id}`);
        setMessages(opening);
        router.push(`/chat?conversation=${encodeURIComponent(conversation.id)}`);
      }
      const optimistic: MessageOut = {
        id: `pending-${Date.now()}`,
        conversation_id: targetId,
        role: "user",
        content,
        created_at: new Date().toISOString(),
      };
      setMessages((current) => [...current, optimistic]);
      setDraft("");
      // Réponse en flux : un message « en cours » est rempli au fil des morceaux reçus,
      // puis remplacé par la réponse finale enregistrée (et contrôlée) par le Backend.
      const streamingId = `pending-assistant-${Date.now()}`;
      let streamed = "";
      const reply = await sendMessageStream(targetId, content, token, accessToken ?? undefined, {
        onToken: (chunk) => {
          streamed += chunk;
          const text = streamed;
          setMessages((current) => {
            const others = current.filter((item) => item.id !== streamingId);
            return [
              ...others,
              {
                id: streamingId,
                conversation_id: targetId,
                role: "assistant",
                content: text,
                created_at: new Date().toISOString(),
              },
            ];
          });
        },
      });
      setMessages((current) => {
        const known = new Set([reply.user_message.id, reply.assistant_message.id]);
        return [
          ...current.filter(
            (item) =>
              item.id !== optimistic.id && item.id !== streamingId && !known.has(item.id),
          ),
          reply.user_message,
          reply.assistant_message,
        ];
      });
      setMessagesKey(
        `${user ? `user:${user.id}` : `session:${token}`}:${targetId}`,
      );
      // Le Backend nomme la conversation avec le début du premier message.
      setConversations((current) =>
        current.map((item) =>
          item.id === targetId && !item.title
            ? { ...item, title: content.slice(0, 50) }
            : item,
        ),
      );
    } catch (error) {
      setMessages((current) =>
        current.filter((item) => !item.id.startsWith("pending-")),
      );
      setDraft(content);
      setSendError(getErrorMessage(error));
    } finally {
      setSending(false);
    }
  }

  async function handleLoadMore() {
    if (
      !sessionToken ||
      loadingMore ||
      !hasMore ||
      isSessionBlocked ||
      listScope !== listQueryKey
    ) return;

    setLoadingMore(true);
    setListError(null);
    try {
      const result = await getConversations(
        sessionToken,
        accessToken ?? undefined,
        displayedConversations.length,
        PAGE_SIZE,
      );
      setConversations((current) => {
        const knownIds = new Set(current.map((item) => item.id));
        return [...current, ...result.filter((item) => !knownIds.has(item.id))];
      });
      setHasMore(result.length === PAGE_SIZE);
    } catch (error) {
      setListError(getErrorMessage(error));
    } finally {
      setLoadingMore(false);
    }
  }

  const canCreate =
    ready && !isSessionBlocked;
  const visibleMessages = messagesKey === activeDetailKey ? messages : [];
  // Mode visiteur : l'invitation à créer un compte accompagne la dernière réponse terminée.
  const lastAnswerId = !isStudent && !sending
    ? [...visibleMessages]
        .reverse()
        .find((item) => item.role === "assistant" && !item.id.startsWith("pending-"))?.id
    : undefined;

  return (
    <div className="container-page py-8 sm:py-10">
      <header className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="mb-2 text-sm font-semibold uppercase tracking-wide text-turquoise-700">
            SmartCampus AI
          </p>
          <h1 className="text-3xl font-bold text-navy-800">
            Votre espace de conversation
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-text-muted">
            {user
              ? "Mode étudiant : l’assistant vous pose quelques questions sur votre parcours, puis vous recommande les licences adaptées. Vous pouvez aussi lui poser vos questions à tout moment."
              : "Discutez avec l’assistant d’orientation SmartCampus. Vos échanges de visiteur sont rattachés à votre compte dès votre inscription."}
          </p>
        </div>
        <div className="inline-flex items-center gap-2 self-start rounded-full border border-border bg-white px-3 py-2 text-sm text-navy-700 sm:self-auto">
          {user ? (
            <>
              <UserRound className="h-4 w-4 text-turquoise-700" />
              <span className="max-w-48 truncate">
                {user.full_name || user.email}
              </span>
              <span className="rounded-full bg-turquoise-50 px-2 py-0.5 text-xs font-semibold text-turquoise-800">
                Étudiant
              </span>
            </>
          ) : (
            <>
              <LockKeyhole className="h-4 w-4 text-turquoise-700" />
              <span>Visiteur</span>
            </>
          )}
        </div>
      </header>

      {startupError && (
        <Alert
          variant="error"
          title="La session n’a pas pu être préparée"
          className="mb-6"
        >
          <p>{startupError}</p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-3 font-semibold underline underline-offset-2"
          >
            Réessayer
          </button>
        </Alert>
      )}

      {sessionConflict && (
        <Alert
          variant="warning"
          title="Cette session appartient déjà à un autre compte"
          className="mb-6"
        >
          La conversation n’a pas été transférée à ce compte. Déconnectez-vous
          puis connectez-vous au compte auquel la session a été rattachée. Aucun
          historique local ne peut remplacer les données du Backend.
        </Alert>
      )}

      {inaccessibleNotice && !conversationId && (
        <Alert
          variant="info"
          title="Cette conversation n’est pas disponible ici"
          className="mb-6"
        >
          Le lien ouvert correspond à une conversation d’une autre session ou d’un
          compte. {user
            ? "Une nouvelle conversation vous attend ci-dessous."
            : "Si elle est à vous, connectez-vous pour la retrouver ; sinon, posez simplement votre question ci-dessous."}
          <div className="mt-3 flex flex-wrap gap-3">
            {!user && (
              <Link
                href={`/login?returnTo=${encodeURIComponent(
                  `/chat?conversation=${encodeURIComponent(inaccessibleNotice)}`,
                )}`}
                className="inline-flex min-h-10 items-center rounded-lg bg-navy-800 px-4 text-sm font-semibold text-white hover:bg-navy-700"
              >
                Se connecter
              </Link>
            )}
            <button
              type="button"
              onClick={() => setInaccessibleNotice(null)}
              className="inline-flex min-h-10 items-center rounded-lg border border-navy-300 px-4 text-sm font-semibold text-navy-800 hover:bg-navy-50"
            >
              Fermer
            </button>
          </div>
        </Alert>
      )}

      {signInRequired && !sessionConflict && (
        <Alert
          variant="info"
          title="Votre session est rattachée à un compte"
          className="mb-6"
        >
          Connectez-vous avec le compte associé pour retrouver vos conversations.
          <div className="mt-3 flex flex-wrap gap-3">
            <Link
              href={loginHref}
              className="inline-flex min-h-10 items-center rounded-lg bg-navy-800 px-4 text-sm font-semibold text-white hover:bg-navy-700"
            >
              Se connecter
            </Link>
            <Link
              href={registerHref}
              className="inline-flex min-h-10 items-center rounded-lg border border-navy-300 px-4 text-sm font-semibold text-navy-800 hover:bg-navy-50"
            >
              Créer un compte
            </Link>
          </div>
        </Alert>
      )}

      <div className="grid gap-5 lg:grid-cols-[minmax(17rem,0.8fr)_minmax(0,1.7fr)]">
        <Card className="flex min-h-80 flex-col p-0">
          <div className="flex items-center justify-between gap-3 border-b border-border p-5">
            <div className="min-w-0">
              <h2 className="font-bold text-navy-800">Conversations</h2>
              <p className="mt-1 text-xs text-text-muted">
                Historique fourni par le Backend
              </p>
            </div>
            <Button
              size="icon"
              variant="secondary"
              aria-label="Créer une conversation"
              title="Créer une conversation"
              disabled={!canCreate || creating}
              loading={creating}
              onClick={handleCreateConversation}
            >
              {!creating && <Plus className="h-5 w-5" />}
            </Button>
          </div>

          <div className="flex-1 p-3">
            {isSessionBlocked ? (
              <p className="px-3 py-6 text-center text-sm text-text-muted">
                Connectez-vous pour charger les conversations rattachées à
                votre compte.
              </p>
            ) : displayedListLoading ? (
              <CenteredSpinner
                label="Chargement des conversations..."
                className="py-10"
              />
            ) : displayedListError ? (
              <div className="p-3" role="alert">
                <p className="text-sm leading-relaxed text-red-700">
                  {displayedListError}
                </p>
                <button
                  type="button"
                  onClick={() => window.location.reload()}
                  className="mt-2 text-sm font-semibold text-navy-800 underline"
                >
                  Recharger
                </button>
              </div>
            ) : displayedConversations.length === 0 ? (
              <div className="px-3 py-8 text-center">
                <MessageSquare className="mx-auto mb-3 h-7 w-7 text-navy-300" />
                <p className="text-sm font-semibold text-navy-800">
                  Aucune conversation enregistrée
                </p>
                <p className="mt-1 text-xs leading-relaxed text-text-muted">
                  Créez une conversation pour qu’elle soit conservée par le
                  Backend.
                </p>
              </div>
            ) : (
              <ul className="flex max-h-[28rem] flex-col gap-1 overflow-y-auto">
                {displayedConversations.map((conversation) => {
                  const selected = conversation.id === conversationId;
                  return (
                    <li key={conversation.id}>
                      <button
                        type="button"
                        aria-current={selected ? "page" : undefined}
                        onClick={() =>
                          router.push(
                            `/chat?conversation=${encodeURIComponent(conversation.id)}`,
                          )
                        }
                        className={`w-full rounded-lg px-3 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-turquoise-500 ${
                          selected
                            ? "bg-turquoise-50 text-turquoise-900"
                            : "text-navy-800 hover:bg-navy-50"
                        }`}
                      >
                        <span className="block truncate text-sm font-semibold">
                          {conversation.title || "Conversation sans titre"}
                        </span>
                        <span className="mt-1 inline-flex items-center gap-1.5 text-xs text-text-muted">
                          <Clock3 className="h-3.5 w-3.5" />
                          {formatConversationDate(conversation.created_at)}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>

          {hasMore &&
            !displayedListLoading &&
            !isSessionBlocked &&
                listScope === listQueryKey && (
            <div className="border-t border-border p-3">
              <Button
                variant="ghost"
                fullWidth
                loading={loadingMore}
                onClick={handleLoadMore}
              >
                Charger plus
              </Button>
            </div>
          )}
        </Card>

        <Card className="flex min-h-[26rem] flex-col overflow-hidden p-0">
          <div className="flex items-center gap-3 border-b border-border px-5 py-4 sm:px-6">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-navy-800 text-white">
              <MessageSquare className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <h2 className="truncate font-bold text-navy-800">
                {displayedActiveConversation?.title || "Nouvelle conversation"}
              </h2>
              <p className="text-xs text-text-muted">
                {displayedActiveConversation
                  ? `Créée le ${formatConversationDate(displayedActiveConversation.created_at)}`
                  : "Conversation visiteur"}
              </p>
            </div>
            {displayedActiveConversation && (
              <span className="rounded-full bg-turquoise-50 px-2.5 py-1 text-xs font-semibold text-turquoise-800">
                Enregistrée
              </span>
            )}
          </div>

          <div className="flex flex-1 flex-col items-center justify-center p-6 text-center sm:p-10">
            {displayedDetailLoading ? (
              <CenteredSpinner
                label="Récupération de la conversation..."
                className="py-8"
              />
            ) : displayedDetailError ? (
              <div className="max-w-md" role="alert">
                <AlertCircle className="mx-auto mb-3 h-8 w-8 text-amber-500" />
                <p className="text-sm leading-relaxed text-text-muted">
                  {displayedDetailError}
                </p>
                <p className="mt-2 text-sm leading-relaxed text-text-muted">
                  {user
                    ? "Écrivez un message pour démarrer une nouvelle conversation."
                    : "Si elle appartient à votre compte, connectez-vous pour la retrouver. Sinon, écrivez un message pour démarrer une nouvelle conversation."}
                </p>
                {!user && (
                  <Link
                    href={loginHref}
                    className="mt-4 inline-flex min-h-10 items-center rounded-lg bg-navy-800 px-4 text-sm font-semibold text-white hover:bg-navy-700"
                  >
                    Se connecter
                  </Link>
                )}
              </div>
            ) : displayedActiveConversation ? (
              <div
                ref={scrollRef}
                className="flex max-h-[32rem] w-full flex-1 flex-col gap-3 self-stretch overflow-y-auto text-left"
              >
                {visibleMessages.length === 0 && !sending && (
                  <p className="m-auto max-w-md text-center text-sm text-text-muted">
                    Posez votre question sur les formations IIT / ISB, les
                    conditions d’admission ou les tarifs. L’assistant
                    SmartCampus vous répond.
                  </p>
                )}
                {visibleMessages.map((message) => (
                  <div
                    key={message.id}
                    className={`flex gap-2 ${message.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    {message.role !== "user" && (
                      <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-navy-800 text-white">
                        <Bot className="h-4 w-4" />
                      </span>
                    )}
                    {message.role === "user" ? (
                      <p className="max-w-[80%] whitespace-pre-wrap break-words rounded-2xl bg-turquoise-500 px-4 py-2.5 text-sm leading-relaxed text-white">
                        {message.content}
                      </p>
                    ) : (
                      <div className="flex max-w-[80%] flex-col gap-2">
                        <div className="break-words rounded-2xl bg-navy-50 px-4 py-2.5 text-sm leading-relaxed text-navy-800">
                          <MessageMarkdown content={message.content} />
                        </div>
                        {message.id === lastAnswerId && (
                          <div className="flex flex-wrap items-center gap-2">
                            <Link
                              href={registerHref}
                              className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-navy-800 px-3 text-xs font-semibold text-white hover:bg-navy-700"
                            >
                              <UserPlus className="h-4 w-4" />
                              Créer mon compte
                            </Link>
                            <span className="text-xs text-text-muted">
                              Gratuit · vous pouvez continuer sans compte
                            </span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
                {sending && !visibleMessages.some((m) => m.id.startsWith("pending-assistant-")) && (
                  <p
                    className="flex items-center gap-2 text-xs text-text-muted"
                    aria-live="polite"
                  >
                    <Bot className="h-4 w-4" /> L’assistant rédige sa réponse…
                  </p>
                )}
              </div>
            ) : (
              <div className="max-w-md">
                <span className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-turquoise-50 text-turquoise-700">
                  <MessageSquare className="h-7 w-7" />
                </span>
                <h3 className="mb-2 text-lg font-bold text-navy-800">
                  {conversationId
                    ? "Conversation non disponible"
                    : "Votre espace est prêt"}
                </h3>
                <p className="text-sm leading-relaxed text-text-muted">
                  {conversationId
                    ? "Sélectionnez une conversation accessible depuis cette session ou créez-en une nouvelle."
                    : "Créez une conversation ou sélectionnez un élément de l’historique pour consulter les informations disponibles."}
                </p>
                {!conversationId && (
                  <Button
                    className="mt-5"
                    variant="secondary"
                    leftIcon={<Plus className="h-4 w-4" />}
                    disabled={!canCreate || creating}
                    loading={creating}
                    onClick={handleCreateConversation}
                  >
                    Créer une conversation
                  </Button>
                )}
              </div>
            )}
          </div>

          {createError && (
            <div className="px-5 pb-3 sm:px-6" role="alert">
              <p className="text-sm text-red-700">{createError}</p>
            </div>
          )}

          <form
            onSubmit={handleSend}
            className="border-t border-border bg-bg/70 p-4 sm:p-5"
          >
            {sendError && (
              <p className="mb-2 text-sm text-red-700" role="alert">
                {sendError}
              </p>
            )}
            <div className="flex gap-3">
              <textarea
                aria-label="Message"
                value={draft}
                maxLength={5000}
                disabled={!canCreate || sending}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
                placeholder="Écrivez votre question… (Entrée pour envoyer)"
                rows={2}
                className="min-h-12 flex-1 resize-none rounded-lg border border-border bg-white px-4 py-3 text-sm text-navy-800 placeholder:text-text-subtle focus:border-turquoise-500 focus:outline-none focus:ring-2 focus:ring-turquoise-500/20 disabled:bg-slate-50"
              />
              <Button
                type="submit"
                size="icon"
                aria-label="Envoyer un message"
                title="Envoyer"
                loading={sending}
                disabled={!canCreate || sending || !draft.trim()}
              >
                {!sending && <Send className="h-4 w-4" />}
              </Button>
            </div>
            <p className="mt-2 text-xs text-text-muted">
              {user
                ? "Vos échanges sont enregistrés dans votre compte candidat."
                : "Session visiteur : créez un compte candidat pour conserver vos échanges."}
            </p>
          </form>
        </Card>
      </div>
    </div>
  );
}
