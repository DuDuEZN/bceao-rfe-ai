import { useCallback, useEffect, useState } from "react";
import { ChatSidebar } from "./components/ChatSidebar";
import { ChatThread } from "./components/ChatThread";
import { MessageComposer } from "./components/MessageComposer";
import {
  ChatApiResponse,
  ChatMessage,
  MotifInfo,
  SessionInfo,
  TransferSpec,
  EMPTY_TRANSFER,
} from "./types";

export default function App() {
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [transfer, setTransfer] = useState<TransferSpec>(EMPTY_TRANSFER);
  const [motifs, setMotifs] = useState<MotifInfo[]>([]);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const chargerSessions = useCallback(async () => {
    const r = await fetch("/api/sessions");
    if (r.ok) setSessions((await r.json()).sessions);
  }, []);

  useEffect(() => {
    chargerSessions();
    fetch("/api/referentiel/motifs")
      .then((r) => (r.ok ? r.json() : { motifs: [] }))
      .then((d) => setMotifs(d.motifs ?? []))
      .catch(() => setMotifs([]));
  }, [chargerSessions]);

  const ouvrirSession = useCallback(async (id: number) => {
    const r = await fetch(`/api/sessions/${id}`);
    if (!r.ok) return;
    const detail = await r.json();
    setSessionId(id);
    setMessages(
      detail.messages.map((m: ChatMessage) => ({
        id: m.id,
        role: m.role,
        contenu: m.contenu,
        meta: m.meta ?? {},
      }))
    );
  }, []);

  const nouvelleSession = useCallback(() => {
    setSessionId(null);
    setMessages([]);
    setTransfer(EMPTY_TRANSFER);
  }, []);

  const envoyer = useCallback(
    async (texte: string, fichiers: File[]) => {
      if (!texte.trim() && fichiers.length === 0) return;
      setErreur(null);
      setEnCours(true);
      setMessages((prev) => [
        ...prev,
        {
          id: `local-${Date.now()}`,
          role: "user",
          contenu: texte,
          meta: {
            scans: fichiers.map((f) => ({
              nom_fichier: f.name,
              type_document: "?",
              score_lisibilite: -1,
              anomalies_visuelles: [],
            })),
          },
        },
      ]);
      const fd = new FormData();
      fd.append("message", texte);
      if (sessionId) fd.append("session_id", String(sessionId));
      fichiers.forEach((f) => fd.append("files", f));
      if (transfer.motif) fd.append("motif", transfer.motif);
      if (transfer.sens) fd.append("sens", transfer.sens);
      if (transfer.montant) fd.append("montant", transfer.montant);
      if (transfer.devise) fd.append("devise", transfer.devise);
      if (transfer.contrevaleurFcfa) fd.append("contrevaleur_fcfa", transfer.contrevaleurFcfa);
      if (transfer.paysContrepartie) fd.append("pays_contrepartie", transfer.paysContrepartie);
      if (transfer.zoneUemoa !== "") fd.append("zone_uemoa", transfer.zoneUemoa);
      if (transfer.typeReglement) fd.append("type_reglement", transfer.typeReglement);
      if (transfer.dateOperation) fd.append("date_operation", transfer.dateOperation);
      if (transfer.observations) fd.append("observations", transfer.observations);
      try {
        const r = await fetch("/api/chat/message", { method: "POST", body: fd });
        if (!r.ok) {
          const detail = await r.json().catch(() => ({}));
          throw new Error(detail.detail ?? `Erreur ${r.status}`);
        }
        const reponse: ChatApiResponse = await r.json();
        setSessionId(reponse.session_id);
        setMessages((prev) => [
          ...prev,
          {
            id: reponse.message_id,
            role: "assistant",
            contenu: reponse.contenu_markdown,
            meta: {
              type: reponse.type as ChatMessage["meta"]["type"],
              questions: reponse.questions,
              sources: reponse.sources,
              scans: reponse.scans,
              audit: reponse.audit,
            },
          },
        ]);
        chargerSessions();
      } catch (e) {
        setErreur(e instanceof Error ? e.message : "Erreur inconnue");
      } finally {
        setEnCours(false);
      }
    },
    [sessionId, transfer, chargerSessions]
  );

  return (
    <div className="app">
      <ChatSidebar
        sessions={sessions}
        sessionId={sessionId}
        transfer={transfer}
        motifs={motifs}
        onOpen={ouvrirSession}
        onNew={nouvelleSession}
        onTransferChange={setTransfer}
      />
      <main className="main">
        <header className="topbar">
          <div>
            <h1>BCEAO RFE — Assistant réglementaire & audit de dossiers</h1>
            <p>Règlement n° 06/2024/CM/UEMOA · Instructions n° 01 à 15/07/2025/RFE (en vigueur depuis le 1er août 2025)</p>
          </div>
        </header>
        {erreur && <div className="erreur">{erreur}</div>}
        <ChatThread messages={messages} enCours={enCours} />
        <MessageComposer disabled={enCours} onSend={envoyer} transfer={transfer} motifs={motifs} onTransferChange={setTransfer} />
      </main>
    </div>
  );
}
