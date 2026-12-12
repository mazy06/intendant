import { Location, NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  DestroyRef,
  OnInit,
  computed,
  inject,
  linkedSignal,
  resource,
  signal,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { map } from 'rxjs';

import { Api } from '../api/api';
import { deciderDemandeBrouillon } from '../api/fn/documents/decider-demande-brouillon';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { listerPiecesRecues } from '../api/fn/documents/lister-pieces-recues';
import { ControlePiece } from '../api/models/controle-piece';
import { DraftDecision } from '../api/models/draft-decision';
import { DraftRequest } from '../api/models/draft-request';
import { PieceRecue } from '../api/models/piece-recue';
import { PiecesRecues } from '../api/models/pieces-recues';
import { UiAlert } from '../ui/alert/alert';
import { UI_MODAL_OPTIONS } from '../ui/modal/ui-modal';
import { UiResetFilters } from '../ui/reset-filters/reset-filters';
import { UiSearchField } from '../ui/search-field/search-field';
import { UiViewState } from '../ui/view-state/view-state';
import { EvidenceDetail, UiEvidenceCard } from '../ui/visuals/evidence-card';
import { ReceivedPdfPreview } from './received-pdf-preview';
import { IntakeSourcesDialog } from './intake-sources-dialog';
import { ReceivedPiecesNavigation } from './received-pieces-return';
import { ReceivedSupplierContext, isApprovedInvoice } from './received-supplier-context';
import { ReceivedXmlPreview } from './received-xml-preview';
import { workspaceScope, withinScope } from '../workspace/workspace-scope';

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
const controlCounts = {
  anomalie: ['anomalie', 'anomalies'],
  indisponible: ['indisponible', 'indisponibles'],
  conforme: ['conforme', 'conformes'],
  non_applicable: ['non applicable', 'non applicables'],
} satisfies Record<ControlePiece['statut'], [string, string]>;

const controlsStep = 'controles_deterministes';
const extractionStep = 'extraction_pdf';
const validationStep = 'decision_document';
const draftStep = 'action_erp';
const draftRequestStep = 'demande_brouillon';
const draftRequestLabels: Record<DraftRequest['statut'], string> = {
  en_attente_validation: 'En attente',
  autorisee: 'Autorisée',
  refusee: 'Refusée',
  brouillon_cree: 'Brouillon créé',
  csv_exporte: 'CSV exporté',
  a_reprendre: 'Envoi à reprendre',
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
  selector: 'app-received-pieces-page',
  imports: [
    NgTemplateOutlet,
    MatButtonModule,
    MatDialogModule,
    MatFormFieldModule,
    MatSelectModule,
    RouterLink,
    UiResetFilters,
    UiSearchField,
    UiViewState,
    UiAlert,
    UiEvidenceCard,
    ReceivedPdfPreview,
    ReceivedSupplierContext,
    ReceivedXmlPreview,
  ],
  templateUrl: './received-pieces-page.html',
  styleUrl: './received-pieces-page.scss',
})
export class ReceivedPiecesPage implements OnInit {
  private readonly api = inject(Api);
  private readonly dialog = inject(MatDialog);
  private readonly route = inject(ActivatedRoute);
  private readonly location = inject(Location);
  private readonly saved = (this.location.getState() as ReceivedPiecesNavigation | null)
    ?.receivedPieces;
  private readonly results = signal<PiecesRecues | null>(null);
  private nextPage = 1;
  private restoreThrough = Math.max(1, this.saved?.pages ?? 1);
  private request = 0;
  private searchDelay?: ReturnType<typeof setTimeout>;

  protected readonly loading = signal(false);
  protected readonly error = signal('');
  protected readonly reference = signal(this.saved?.reference ?? '');
  protected readonly unit = signal(this.saved?.unit ?? '');
  protected readonly scope = workspaceScope((scope) => {
    if (!withinScope(this.unit(), scope)) this.unit.set('');
    this.restart();
  });
  protected readonly status = signal<PieceRecue['statut'] | ''>(this.saved?.status ?? '');
  protected readonly restoredScroll = signal(this.saved?.scrollTop ?? 0);
  protected readonly scrollTop = signal(this.saved?.scrollTop ?? 0);
  protected readonly units = signal<string[]>([]);
  protected readonly filterVersion = signal(0);
  protected readonly statusOptions = Object.entries({ ...statusLabels, a_revoir: 'À revoir' });
  protected readonly hasFilters = computed(
    () => !!(this.reference().trim() || this.unit() || this.status()),
  );
  protected readonly openingOriginal = signal(false);
  protected readonly originalError = signal<{ pieceId: string; message: string } | null>(null);
  protected readonly hasNext = computed(() => this.results()?.page_suivante ?? false);
  protected readonly initialLoading = computed(() => this.loading() && !this.results());
  private readonly routePiece = toSignal(
    this.route.queryParamMap.pipe(map((params) => params.get('piece'))),
  );
  protected readonly requestedId = linkedSignal(
    () => this.routePiece() ?? this.saved?.pieceId ?? null,
  );
  protected readonly requestedPiece = resource({
    params: () => this.requestedId() || undefined,
    loader: async ({ params }) => {
      const { pieces } = await this.api.invoke(listerPiecesRecues, { piece_id: params });
      return pieces[0] ?? null;
    },
  });
  private readonly records = computed(() => {
    const records = this.results()?.pieces ?? [];
    if (!this.requestedPiece.hasValue()) return records;
    const requested = this.requestedPiece.value();
    if (!requested) return records;
    if (this.saved && !this.saved.pinned) return records;
    const listed = records.find((piece) => piece.id === requested.id);
    return [listed ?? requested, ...records.filter((piece) => piece.id !== requested.id)];
  });
  private readonly draftUpdates = signal(new Map<string, DraftRequest>());
  protected readonly activeDraftDecision = signal<string | null>(null);
  protected readonly draftDecisionError = signal<{ pieceId: string; message: string } | null>(null);
  protected readonly pieces = computed(() =>
    this.records().map((piece) => toEvidence(piece, this.draftRequestFor(piece))),
  );
  protected readonly fallbackDetail = computed(() => {
    const piece = this.requestedPiece.hasValue() ? this.requestedPiece.value() : null;
    return piece ? toEvidence(piece, this.draftRequestFor(piece)) : undefined;
  });
  private readonly detailRecords = computed(() => {
    const records = new Map(this.records().map((piece) => [piece.id, piece]));
    const requested = this.requestedPiece.hasValue() ? this.requestedPiece.value() : null;
    if (requested) records.set(requested.id, requested);
    return records;
  });
  protected readonly mimeById = computed(
    () => new Map(Array.from(this.detailRecords(), ([id, piece]) => [id, piece.type_mime])),
  );
  protected readonly recordsById = this.detailRecords;
  protected readonly isApprovedInvoice = isApprovedInvoice;
  protected readonly controlsByPiece = computed(
    () =>
      new Map(
        Array.from(this.detailRecords(), ([id, piece]) => {
          const controls = piece.controles ?? [];
          return [
            id,
            {
              toReview: controls.filter(isReviewControl),
              others: controls.filter((control) => !isReviewControl(control)),
            },
          ];
        }),
      ),
  );
  protected readonly controlsStep = controlsStep;
  protected readonly extractionStep = extractionStep;
  protected readonly validationStep = validationStep;
  protected readonly draftStep = draftStep;
  protected readonly draftRequestStep = draftRequestStep;
  protected readonly controlLabels = controlLabels;
  protected readonly draftStatusLabels = {
    brouillon_cree: 'Brouillon créé',
    a_reprendre: 'Envoi à reprendre',
    csv_exporte: 'CSV exporté',
  };
  protected readonly erpLabels = { odoo: 'Odoo', erpnext: 'ERPNext', csv: 'CSV' };
  private readonly controlStates = {
    conforme: 'Conforme',
    anomalie: 'Anomalie',
    indisponible: 'Indisponible',
    non_applicable: 'Non applicable',
  };
  protected readonly rangeById = computed(
    () => new Map(Array.from(this.detailRecords(), ([id, piece]) => [id, piece.plage_pdf])),
  );

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      clearTimeout(this.searchDelay);
      this.request++;
    });
  }

  ngOnInit(): void {
    void this.loadMore();
  }

  protected openSources(): void {
    this.dialog.open(IntakeSourcesDialog, {
      ...UI_MODAL_OPTIONS,
      width: '33rem',
      data: { unit: this.unit(), onSync: () => this.restart() },
    });
  }

  protected labelForControlState(status: ControlePiece['statut']): string {
    return this.controlStates[status];
  }

  protected draftRequestFor(piece: PieceRecue): DraftRequest | null | undefined {
    return this.draftUpdates().get(piece.id) ?? piece.demande_brouillon;
  }

  protected async decideDraft(
    piece: PieceRecue,
    request: DraftRequest,
    decision: DraftDecision['decision'],
  ): Promise<void> {
    if (this.activeDraftDecision()) return;
    this.activeDraftDecision.set(piece.id);
    this.draftDecisionError.set(null);
    try {
      const updated = await this.api.invoke(deciderDemandeBrouillon, {
        piece_id: piece.id,
        body: { version: request.version, decision },
      });
      this.draftUpdates.update((current) => new Map(current).set(piece.id, updated));
    } catch (error) {
      this.draftDecisionError.set({
        pieceId: piece.id,
        message:
          error instanceof HttpErrorResponse && error.status === 409
            ? 'La demande a changé. Actualisez la page pour voir son nouvel état.'
            : 'Impossible d’enregistrer la décision. Réessayez.',
      });
    } finally {
      this.activeDraftDecision.set(null);
    }
  }

  protected returnState(pieceId: string): ReceivedPiecesNavigation {
    return {
      receivedPieces: {
        pieceId,
        reference: this.reference(),
        unit: this.unit(),
        status: this.status(),
        pages: this.nextPage - 1,
        scrollTop: this.scrollTop(),
        pinned: this.requestedId() === pieceId && (!this.saved || this.saved.pinned),
      },
    };
  }

  protected rememberReturn(pieceId: string): void {
    this.location.replaceState(this.location.path(), '', {
      ...(this.location.getState() as object),
      ...this.returnState(pieceId),
    });
  }

  protected search(reference: string): void {
    const unchanged = this.reference().trim() === reference.trim();
    this.reference.set(reference);
    if (!unchanged) this.restart(true);
  }

  protected selectUnit(unit: string): void {
    this.unit.set(unit);
    this.restart();
  }

  protected selectStatus(status: PieceRecue['statut'] | ''): void {
    this.status.set(status);
    this.restart();
  }

  protected resetFilters(): void {
    this.reference.set('');
    this.unit.set('');
    this.status.set('');
    this.restart();
  }

  private restart(debounce = false): void {
    clearTimeout(this.searchDelay);
    const version = ++this.request;
    this.requestedId.set(null);
    this.restoredScroll.set(0);
    this.scrollTop.set(0);
    this.filterVersion.update((version) => version + 1);
    this.results.set(null);
    this.error.set('');
    this.nextPage = 1;
    this.restoreThrough = 1;
    this.loading.set(debounce);
    if (!debounce) {
      void this.loadMore();
      return;
    }
    this.searchDelay = setTimeout(() => {
      if (version !== this.request) return;
      this.loading.set(false);
      void this.loadMore();
    }, 250);
  }

  protected async loadMore(): Promise<void> {
    const current = this.results();
    if (this.loading() || current?.page_suivante === false) return;
    const version = ++this.request;
    this.loading.set(true);
    this.error.set('');
    try {
      const filters = {
        reference: this.reference().trim() || undefined,
        perimetre: this.scope() || undefined,
        uo: this.unit() || undefined,
        statut: this.status() || undefined,
      };
      const all = new Map(current?.pieces.map((piece) => [piece.id, piece]));
      let page = this.nextPage;
      let next: PiecesRecues;
      do {
        next = await this.api.invoke(listerPiecesRecues, { page, ...filters });
        if (version !== this.request) return;
        if (page === 1) this.units.set(next.unites ?? []);
        for (const piece of next.pieces) all.set(piece.id, piece);
        page++;
      } while (page <= this.restoreThrough && next.page_suivante);
      this.nextPage = page;
      this.results.set({ ...next, pieces: [...all.values()] });
    } catch (error) {
      if (version !== this.request) return;
      this.error.set(
        error instanceof HttpErrorResponse && error.status === 401
          ? 'Votre session a expiré. Rechargez la page pour vous reconnecter.'
          : 'La liste des pièces est momentanément indisponible.',
      );
    } finally {
      if (version === this.request) this.loading.set(false);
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

function toEvidence(piece: PieceRecue, request?: DraftRequest | null): EvidenceDetail {
  const format = mimeLabels[piece.type_mime] ?? piece.type_mime;
  const reasonStep =
    (piece.action_erp?.statut === 'a_reprendre' &&
    piece.etapes.some((step) => step.code === draftStep)
      ? draftStep
      : piece.etapes.find((step) => step.statut === 'bloquee')?.code) ??
    (piece.statut === 'attente_extraction' &&
    piece.etapes.some((step) => step.code === extractionStep)
      ? extractionStep
      : undefined);
  const controls = piece.controles ?? [];
  const controlsSummary = summarizeControls(controls);
  const draftNeedsRetry =
    piece.action_erp?.statut === 'a_reprendre' || request?.statut === 'a_reprendre';
  const draftRefused = request?.statut === 'refusee';
  const blocked =
    draftNeedsRetry || draftRefused || piece.etapes.some((step) => step.statut === 'bloquee');
  const state = draftNeedsRetry
    ? draftRequestLabels.a_reprendre
    : draftRefused
      ? 'Demande de brouillon refusée'
      : pieceState(piece, blocked);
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
    verified: piece.statut === 'termine' && !blocked,
    steps: [
      ...piece.etapes.map((step) => {
        const showsControls = step.code === controlsStep && !!controlsSummary;
        const showsValidation = step.code === validationStep && !!piece.validation_accessible;
        const showsSupplierContext = step.code === validationStep && isApprovedInvoice(piece);
        const showsMemory = step.code === extractionStep && !!piece.memoire_fournisseur;
        const showsErp = step.code === draftStep && !!piece.action_erp;
        const alreadyShown =
          showsControls && controls.some((control) => control.motif === piece.motif);
        const reason =
          step.code === reasonStep && !alreadyShown ? (piece.motif ?? undefined) : undefined;
        if (
          !showsControls &&
          !showsValidation &&
          !showsSupplierContext &&
          !showsMemory &&
          !showsErp &&
          !reason
        )
          return step;

        return {
          ...step,
          statusLabel: showsControls && step.statut === 'bloquee' ? 'À vérifier' : undefined,
          details: {
            summary: showsControls ? controlsSummary : undefined,
            reason,
            open: step.statut === 'bloquee' || showsValidation || !!reason,
          },
        };
      }),
      ...(request ? [draftReviewStep(request)] : []),
    ],
    reason: reasonStep ? undefined : piece.motif,
  };
}

function pieceState(piece: PieceRecue, blocked: boolean): string {
  if (
    piece.statut === 'a_revoir' &&
    piece.etapes.some((step) => step.code === controlsStep && step.statut === 'bloquee')
  ) {
    return 'Contrôles à revoir';
  }
  if (piece.statut === 'termine' && blocked) return 'Traitement bloqué';
  if (piece.validation && !blocked && piece.statut !== 'echec' && piece.statut !== 'arrete') {
    return validationLabels[piece.validation];
  }
  return statusLabels[piece.statut];
}

function draftReviewStep(request: DraftRequest): NonNullable<EvidenceDetail['steps']>[number] {
  const pending = request.statut === 'en_attente_validation';
  const blocked = request.statut === 'refusee' || request.statut === 'a_reprendre';
  return {
    code: draftRequestStep,
    libelle: 'Demande de brouillon ERP',
    statut: pending ? 'en_attente' : blocked ? 'bloquee' : 'terminee',
    statusLabel: draftRequestLabels[request.statut],
    details: pending ? { open: true } : undefined,
  };
}

function isReviewControl(control: ControlePiece): boolean {
  return control.statut === 'anomalie' || control.statut === 'indisponible';
}

function summarizeControls(controls: readonly ControlePiece[]): string {
  const counts = { anomalie: 0, indisponible: 0, conforme: 0, non_applicable: 0 };
  for (const control of controls) counts[control.statut]++;

  return (Object.keys(counts) as ControlePiece['statut'][])
    .filter((status) => counts[status] > 0)
    .map((status) => `${counts[status]} ${controlCounts[status][counts[status] === 1 ? 0 : 1]}`)
    .join(' · ');
}
