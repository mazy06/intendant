import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { listerPiecesRecues } from '../api/fn/documents/lister-pieces-recues';
import { PieceRecue } from '../api/models/piece-recue';
import { PiecesRecues } from '../api/models/pieces-recues';
import { UiAlert } from '../ui/alert/alert';
import { UiViewState } from '../ui/view-state/view-state';
import { EvidenceDetail, UiEvidenceCard } from '../ui/visuals/evidence-card';
import { ReceivedPdfPreview } from './received-pdf-preview';
import { ReceivedXmlPreview } from './received-xml-preview';

const statusLabels: Record<PieceRecue['statut'], string> = {
  en_cours: 'Traitement en cours',
  attente_extraction: 'En attente d’extraction',
  attente_controles: 'En attente de contrôles',
  attente_validation: 'En attente de validation',
  a_revoir: 'Lot à revoir',
  termine: 'Traitement terminé',
  rejete: 'Pièce rejetée',
  arrete: 'Traitement arrêté',
  echec: 'Échec du traitement',
};
const validationLabels = {
  en_attente: 'En attente de validation',
  automatique: 'Validée automatiquement',
  validee: 'Validée',
  corrigee: 'Validée après correction',
  rejetee: 'Pièce rejetée',
} as const;
const controlLabels: Record<string, string> = {
  totaux_coherents: 'Cohérence des totaux',
  format_siren: 'Identifiants SIREN et SIRET',
  format_tva_intracom: 'TVA intracommunautaire',
  format_iban: 'Format de l’IBAN',
  date_valide: 'Dates et échéance',
  doublon: 'Recherche de doublons',
};

const mimeLabels: Partial<Record<string, string>> = {
  'application/pdf': 'PDF',
  'application/xml': 'XML',
  'image/png': 'PNG',
  'image/jpeg': 'JPEG',
  'image/tiff': 'TIFF',
};

const originalTypes = new Set([
  'application/pdf',
  'application/octet-stream',
  'image/jpeg',
  'image/png',
  'text/plain',
]);

@Component({
  imports: [
    MatButtonModule,
    UiViewState,
    UiAlert,
    UiEvidenceCard,
    ReceivedPdfPreview,
    ReceivedXmlPreview,
  ],
  templateUrl: './received-pieces-page.html',
  styleUrl: './received-pieces-page.scss',
})
export class ReceivedPiecesPage implements OnInit {
  private readonly api = inject(Api);
  private readonly results = signal<PiecesRecues | null>(null);
  private requestedPage = 1;

  protected readonly page = signal(1);
  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly openingOriginal = signal(false);
  protected readonly originalError = signal<{ pieceId: string; message: string } | null>(null);
  protected readonly hasNext = computed(() => this.results()?.page_suivante ?? false);
  protected readonly pieces = computed(() => (this.results()?.pieces ?? []).map(toEvidence));
  protected readonly mimeById = computed(
    () => new Map(this.results()?.pieces.map((piece) => [piece.id, piece.type_mime])),
  );
  protected readonly recordsById = computed(
    () => new Map(this.results()?.pieces.map((piece) => [piece.id, piece])),
  );
  protected readonly controlLabels = controlLabels;
  protected readonly controlStates = {
    conforme: 'Conforme',
    anomalie: 'Anomalie',
    indisponible: 'Indisponible',
    non_applicable: 'Non applicable',
  };
  protected readonly rangeById = computed(
    () => new Map(this.results()?.pieces.map((piece) => [piece.id, piece.plage_pdf])),
  );

  ngOnInit(): void {
    void this.load(1);
  }

  protected retry(): void {
    void this.load(this.requestedPage);
  }

  protected async load(page: number): Promise<void> {
    if (this.loading()) return;
    this.requestedPage = page;
    this.loading.set(true);
    this.error.set('');
    this.originalError.set(null);
    try {
      this.results.set(await this.api.invoke(listerPiecesRecues, { page }));
      this.page.set(page);
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse && error.status === 401
          ? 'Votre session a expiré. Rechargez la page pour vous reconnecter.'
          : 'La liste des pièces est momentanément indisponible.',
      );
    } finally {
      this.loading.set(false);
    }
  }

  protected async openOriginal(pieceId: string): Promise<void> {
    if (this.openingOriginal()) return;
    this.originalError.set(null);
    // Ouvrir pendant le clic pour que le navigateur conserve l'autorisation d'ouverture.
    const viewer = window.open('about:blank', '_blank');
    if (!viewer) {
      this.originalError.set({ pieceId, message: 'Le navigateur a bloqué le nouvel onglet.' });
      return;
    }
    viewer.opener = null;
    viewer.document.title = 'Pièce originale · Intendant';
    viewer.document.body.textContent = 'Chargement de la pièce originale…';
    this.openingOriginal.set(true);
    try {
      const file = await this.api.invoke(lirePieceOriginale, { piece_id: pieceId });
      if (!originalTypes.has(file.type.split(';', 1)[0])) {
        throw new Error('Type de fichier original inattendu');
      }
      if (!viewer.closed) {
        const url = URL.createObjectURL(file);
        window.setTimeout(() => URL.revokeObjectURL(url), 120_000);
        const range = this.rangeById().get(pieceId);
        viewer.location.replace(range ? `${url}#page=${range.debut}` : url);
      }
    } catch (error) {
      viewer.close();
      this.originalError.set({
        pieceId,
        message:
          error instanceof HttpErrorResponse && error.status === 401
            ? 'Votre session a expiré. Rechargez la page pour vous reconnecter.'
            : 'Le fichier d’origine est indisponible.',
      });
    } finally {
      this.openingOriginal.set(false);
    }
  }
}

function toEvidence(piece: PieceRecue): EvidenceDetail {
  const format = mimeLabels[piece.type_mime] ?? piece.type_mime;
  const state =
    piece.statut === 'a_revoir' &&
    piece.etapes.some(
      (step) => step.code === 'controles_deterministes' && step.statut === 'bloquee',
    )
      ? 'Contrôles à revoir'
      : piece.validation
        ? validationLabels[piece.validation]
        : statusLabels[piece.statut];
  const unit = piece.uo || 'Groupe';
  const range = piece.plage_pdf;
  const pages = range
    ? range.debut === range.fin
      ? `Page ${range.debut}`
      : `Pages ${range.debut} à ${range.fin}`
    : '';
  return {
    id: piece.id,
    reference: piece.reference,
    title: piece.type_document?.replaceAll('_', ' ') ?? `Document ${format}`,
    origin: pages ? `${unit} · ${pages}` : unit,
    state,
    detail: [piece.reference, state, `Source ${piece.source}`, unit, format, pages]
      .filter(Boolean)
      .join(' · '),
    verified: piece.statut === 'termine',
    steps: piece.etapes,
    reason: piece.motif,
  };
}
