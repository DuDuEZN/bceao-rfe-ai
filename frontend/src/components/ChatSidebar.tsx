import { MotifInfo, SessionInfo, TransferSpec } from "../types";

interface Props {
  sessions: SessionInfo[];
  sessionId: number | null;
  transfer: TransferSpec;
  motifs: MotifInfo[];
  onOpen: (id: number) => void;
  onNew: () => void;
  onTransferChange: (t: TransferSpec) => void;
}

const SENS = [
  { value: "sortie", label: "Sortie de devises" },
  { value: "entree", label: "Entrée de devises" },
];

const REGLEMENTS = [
  { value: "transfert_bancaire", label: "Transfert bancaire" },
  { value: "especes", label: "Espèces" },
  { value: "cheque", label: "Chèque" },
  { value: "carte_bancaire", label: "Carte bancaire" },
  { value: "autre", label: "Autre" },
];

export function ChatSidebar({ sessions, sessionId, transfer, motifs, onOpen, onNew, onTransferChange }: Props) {
  const set = (patch: Partial<TransferSpec>) => onTransferChange({ ...transfer, ...patch });
  const motifChoisi = motifs.find((m) => m.code === transfer.motif);

  return (
    <aside className="sidebar">
      <div className="sidebar-section">
        <button className="btn btn-primary btn-full" onClick={onNew}>
          + Nouvelle conversation
        </button>
      </div>

      <div className="sidebar-section grow">
        <h3>Conversations</h3>
        <ul className="session-list">
          {sessions.map((s) => (
            <li key={s.id}>
              <button className={`session-item ${s.id === sessionId ? "active" : ""}`} onClick={() => onOpen(s.id)}>
                <span className="session-titre">{s.titre}</span>
                <span className="session-meta">{s.nb_messages ?? 0} messages</span>
              </button>
            </li>
          ))}
          {sessions.length === 0 && <li className="vide">Aucune conversation</li>}
        </ul>
      </div>

      <div className="sidebar-section drawer">
        <h3>⚙️ Caractéristiques du transfert</h3>

        <label>
          Motif
          <select value={transfer.motif} onChange={(e) => set({ motif: e.target.value })}>
            <option value="autre">— Sélectionner —</option>
            {motifs.map((m) => (
              <option key={m.code} value={m.code}>
                {m.libelle}
              </option>
            ))}
          </select>
        </label>
        {motifChoisi && (
          <p className="aide">
            {motifChoisi.reference} — {motifChoisi.description}
          </p>
        )}

        <label>
          Sens du flux
          <select value={transfer.sens} onChange={(e) => set({ sens: e.target.value })}>
            <option value="">— Sélectionner —</option>
            {SENS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>

        <div className="ligne-2">
          <label>
            Montant
            <input
              type="number"
              min="0"
              value={transfer.montant}
              onChange={(e) => set({ montant: e.target.value })}
              placeholder="ex. 38000"
            />
          </label>
          <label>
            Devise
            <input
              type="text"
              value={transfer.devise}
              onChange={(e) => set({ devise: e.target.value.toUpperCase() })}
              maxLength={5}
            />
          </label>
        </div>

        <label>
          Contrevaleur FCFA (optionnelle)
          <input
            type="number"
            min="0"
            value={transfer.contrevaleurFcfa}
            onChange={(e) => set({ contrevaleurFcfa: e.target.value })}
            placeholder="calculée si vide"
          />
        </label>

        <div className="ligne-2">
          <label>
            Pays contrepartie
            <input
              type="text"
              value={transfer.paysContrepartie}
              onChange={(e) => set({ paysContrepartie: e.target.value })}
              placeholder="ex. France"
            />
          </label>
          <label>
            Zone UEMOA ?
            <select value={transfer.zoneUemoa} onChange={(e) => set({ zoneUemoa: e.target.value })}>
              <option value="">— ? —</option>
              <option value="true">Oui</option>
              <option value="false">Non</option>
            </select>
          </label>
        </div>

        <label>
          Mode de règlement
          <select value={transfer.typeReglement} onChange={(e) => set({ typeReglement: e.target.value })}>
            <option value="">— Sélectionner —</option>
            {REGLEMENTS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          Date de l'opération
          <input type="date" value={transfer.dateOperation} onChange={(e) => set({ dateOperation: e.target.value })} />
        </label>

        <label>
          Observations (acompte, précisions…)
          <textarea
            rows={2}
            value={transfer.observations}
            onChange={(e) => set({ observations: e.target.value })}
            placeholder="ex. acompte de 40 %"
          />
        </label>
      </div>
    </aside>
  );
}
