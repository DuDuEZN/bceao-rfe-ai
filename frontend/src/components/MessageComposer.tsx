import { useRef, useState } from "react";
import { MotifInfo, TransferSpec } from "../types";

interface Props {
  disabled: boolean;
  transfer: TransferSpec;
  motifs: MotifInfo[];
  onSend: (texte: string, fichiers: File[]) => void;
  onTransferChange: (t: TransferSpec) => void;
}

export function MessageComposer({ disabled, transfer, motifs, onSend, onTransferChange }: Props) {
  const [texte, setTexte] = useState("");
  const [fichiers, setFichiers] = useState<File[]>([]);
  const inputFichierRef = useRef<HTMLInputElement>(null);

  const envoyer = () => {
    onSend(texte.trim(), fichiers);
    setTexte("");
    setFichiers([]);
  };

  const ajouterFichiers = (liste: FileList | null) => {
    if (!liste) return;
    setFichiers((prev) => [...prev, ...Array.from(liste)].slice(0, 10));
  };

  const motifChoisi = motifs.find((m) => m.code === transfer.motif);

  return (
    <footer className="composer">
      {fichiers.length > 0 && (
        <div className="fichiers-attaches">
          {fichiers.map((f, i) => (
            <span key={i} className="scan-badge">
              📎 {f.name}
              <button className="retirer" onClick={() => setFichiers((prev) => prev.filter((_, j) => j !== i))}>
                ✕
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="composer-ligne">
        <button
          className="btn btn-secondaire"
          onClick={() => inputFichierRef.current?.click()}
          disabled={disabled}
          title="Joindre des scans (PDF / images)"
        >
          📎 Scans
        </button>
        <input
          ref={inputFichierRef}
          type="file"
          multiple
          accept="application/pdf,image/png,image/jpeg,image/webp"
          hidden
          onChange={(e) => {
            ajouterFichiers(e.target.files);
            e.target.value = "";
          }}
        />
        <select
          className="rapide"
          value={transfer.motif}
          onChange={(e) => onTransferChange({ ...transfer, motif: e.target.value })}
          title="Motif du transfert"
        >
          <option value="autre">Motif…</option>
          {motifs.map((m) => (
            <option key={m.code} value={m.code}>
              {m.libelle}
            </option>
          ))}
        </select>
        <input
          className="rapide"
          type="number"
          min="0"
          placeholder="Montant"
          value={transfer.montant}
          onChange={(e) => onTransferChange({ ...transfer, montant: e.target.value })}
          title="Montant du transfert"
        />
        <input
          className="rapide devise"
          type="text"
          placeholder="Devise"
          maxLength={5}
          value={transfer.devise}
          onChange={(e) => onTransferChange({ ...transfer, devise: e.target.value.toUpperCase() })}
        />
        <textarea
          rows={2}
          placeholder="Posez une question, décrivez le transfert, ou joignez des scans pour un audit…"
          value={texte}
          onChange={(e) => setTexte(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              envoyer();
            }
          }}
        />
        <button className="btn btn-primary" onClick={envoyer} disabled={disabled}>
          Envoyer
        </button>
      </div>
      {motifChoisi && motifChoisi.code !== "autre" && (
        <p className="aide">
          {motifChoisi.reference} · pièces : {motifChoisi.pieces.join(", ")}
        </p>
      )}
    </footer>
  );
}
