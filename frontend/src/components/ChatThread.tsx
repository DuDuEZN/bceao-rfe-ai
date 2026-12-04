import { useEffect, useRef } from "react";
import { marked } from "marked";
import { ChatMessage } from "../types";
import { AuditReportView } from "./AuditReportView";

interface Props {
  messages: ChatMessage[];
  enCours: boolean;
}

function rendreMarkdown(texte: string): string {
  return marked.parse(texte, { async: false }) as string;
}

export function ChatThread({ messages, enCours }: Props) {
  const finRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    finRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, enCours]);

  return (
    <section className="thread">
      {messages.length === 0 && (
        <div className="accueil">
          <h2>💬 Posez une question réglementaire ou soumettez un dossier</h2>
          <ul>
            <li>« Puis-je payer un fournisseur chinois 40 000 € pour un import de biens ? »</li>
            <li>« Quels documents pour des frais de scolarité au Canada ? »</li>
            <li>Joignez des scans (facture, domiciliation…) + motif pour un audit complet.</li>
          </ul>
        </div>
      )}

      {messages.map((m) => (
        <article key={m.id} className={`message ${m.role}`}>
          <div className="message-entete">
            <span className="auteur">{m.role === "user" ? "Vous" : "Assistant RFE"}</span>
            {m.role === "assistant" && m.meta.type && (
              <span className={`badge badge-${m.meta.type}`}>
                {m.meta.type === "rapport_audit"
                  ? "📋 Audit"
                  : m.meta.type === "simulation"
                    ? "🧮 Simulation"
                    : m.meta.type === "questions_clarification"
                      ? "❓ Clarification"
                      : "📘 Réponse"}
              </span>
            )}
          </div>

          {m.meta.scans && m.meta.scans.length > 0 && (
            <div className="scans">
              {m.meta.scans.map((s, i) => (
                <span
                  key={i}
                  className={`scan-badge ${s.score_lisibilite >= 0 && s.score_lisibilite < 0.5 ? "faible" : ""}`}
                  title={s.anomalies_visuelles?.join(" ; ") || s.resume || ""}
                >
                  📎 {s.nom_fichier}
                  {s.score_lisibilite >= 0 && (
                    <em>
                      {" "}
                      · {s.type_document} · lisibilité {Math.round(s.score_lisibilite * 100)} %
                    </em>
                  )}
                </span>
              ))}
            </div>
          )}

          <div className="markdown" dangerouslySetInnerHTML={{ __html: rendreMarkdown(m.contenu) }} />

          {m.role === "assistant" && m.meta.audit && <AuditReportView audit={m.meta.audit} />}

          {m.meta.sources && m.meta.sources.length > 0 && (
            <details className="sources">
              <summary>📚 Sources réglementaires ({m.meta.sources.length})</summary>
              <ul>
                {m.meta.sources.map((s, i) => (
                  <li key={i}>
                    <strong>{s.texte_reference}</strong> — {s.article_ou_section || s.titre}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </article>
      ))}

      {enCours && (
        <div className="message assistant traitement">
          <span className="spinner" /> Analyse du corpus RFE et des pièces…
        </div>
      )}
      <div ref={finRef} />
    </section>
  );
}
