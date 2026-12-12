import { Location } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import {
  Component,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { ActivatedRoute, Params, Router, RouterLink } from '@angular/router';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { deciderValidation } from '../api/fn/validations/decider-validation';
import { lireValidation } from '../api/fn/validations/lire-validation';
import { listerValidations } from '../api/fn/validations/lister-validations';
import { ValidationDetail } from '../api/models/validation-detail';
import { ValidationFilters } from '../api/models/validation-filters';
import { ValidationInput } from '../api/models/validation-input';
import { ValidationProof } from '../api/models/validation-proof';
import { ValidationQueue } from '../api/models/validation-queue';
import { ValidationZone } from '../api/models/validation-zone';
import { UiAlert } from '../ui/alert/alert';
import { UiResetFilters } from '../ui/reset-filters/reset-filters';
import { UiScrollRegion } from '../ui/scroll-region/scroll-region';
import { UiSearchField } from '../ui/search-field/search-field';
import { UiViewState } from '../ui/view-state/view-state';
import { ReceivedPdfPreview } from './received-pdf-preview';
import { ReceivedPiecesNavigation } from './received-pieces-return';
import { ReceivedXmlPreview } from './received-xml-preview';
import { workspaceScope, withinScope } from '../workspace/workspace-scope';

const reasons: Record<string, string> = {
  changement_iban: 'IBAN modifié',
  fournisseur_inconnu: 'Fournisseur inconnu',
  doublon_probable: 'Doublon probable',
  incoherence_pdf_xml: 'Écart entre le PDF et le XML',
  controles_a_revoir: 'Contrôles à vérifier',
  confiance_insuffisante: 'Confiance insuffisante',
  montant_hors_plafond: 'Plafond automatique',
  schema_invalide: 'Champs à vérifier',
  controles_indisponibles: 'Contrôles indisponibles',
  ecart_totaux: 'Totaux incohérents',
  montants_invalides: 'Montants manquants ou invalides',
  siren_invalide: 'SIREN invalide',
  siret_invalide: 'SIRET invalide',
  tva_invalide: 'Numéro de TVA invalide',
  iban_invalide: 'IBAN invalide',
  date_implausible: 'Date à vérifier',
  echeance_implausible: 'Échéance à vérifier',
  echeance_avant_date: 'Échéance antérieure à la date',
  index_doublons_indisponible: 'Contrôle des doublons indisponible',
  cle_doublon_incomplete: 'Données insuffisantes pour contrôler les doublons',
};

const fieldLabels: Record<string, string> = {
  numero: 'Référence',
  date: 'Date',
  echeance: 'Échéance',
  devise: 'Devise',
  fournisseur_nom: 'Fournisseur',
  fournisseur_tva: 'TVA fournisseur',
  fournisseur_iban: 'IBAN fournisseur',
  total_ht: 'Total HT',
  total_tva: 'TVA',
  total_ttc: 'Total TTC',
};

interface ValidationTablePosition {
  page: number;
  query: Params;
  pieceId: string;
  scrollTop: number;
  scrollLeft: number;
}

@Component({
  selector: 'app-validation-page',
  host: { '[class.validation-list]': '!id()' },
  imports: [
    RouterLink,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatTableModule,
    UiAlert,
    UiResetFilters,
    UiScrollRegion,
    UiSearchField,
    UiViewState,
    ReceivedPdfPreview,
    ReceivedXmlPreview,
  ],
  templateUrl: './validation-page.html',
  styleUrl: './validation-page.scss',
})
export class ValidationPage {
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly location = inject(Location);
  private readonly destroyRef = inject(DestroyRef);
  private readonly heading = viewChild<ElementRef<HTMLHeadingElement>>('heading');
  private readonly tableScroll = viewChild<ElementRef<HTMLElement>>('tableScroll');
  private readonly savedState = this.location.getState() as
    ({ validationTable?: ValidationTablePosition } & ReceivedPiecesNavigation) | null;
  protected readonly returnPosition = this.savedState?.validationTable;
  private readonly tableOffset = signal({ scrollTop: 0, scrollLeft: 0 });
  private request = 0;
  private searchDelay?: ReturnType<typeof setTimeout>;

  protected readonly id = signal<string | null>(null);
  protected readonly queue = signal<ValidationQueue | null>(null);
  protected readonly detail = signal<ValidationDetail | null>(null);
  protected readonly page = signal(1);
  protected readonly reference = signal(this.initialFilter('reference'));
  protected readonly unit = signal(this.initialFilter('uo'));
  protected readonly scope = workspaceScope((scope) => {
    if (!withinScope(this.unit(), scope)) this.unit.set('');
    this.filters.set(null);
    this.page.set(1);
    if (!this.id()) void this.load();
  });
  protected readonly reviewReason = signal(this.initialFilter('motif'));
  protected readonly filters = signal<ValidationFilters | null>(null);
  protected readonly query = computed(() => ({
    reference: this.reference().trim() || null,
    uo: this.unit() || null,
    motif: this.reviewReason() || null,
  }));
  protected readonly hasFilters = computed(() => Object.values(this.query()).some(Boolean));
  protected readonly unitOptions = computed(() =>
    availableOptions(this.filters()?.unites ?? [], this.unit()).sort((a, b) =>
      a.localeCompare(b, 'fr'),
    ),
  );
  protected readonly reasonOptions = computed(() =>
    availableOptions(this.filters()?.motifs ?? [], this.reviewReason()).sort((a, b) =>
      this.reason(a).localeCompare(this.reason(b), 'fr'),
    ),
  );
  protected readonly loading = signal(true);
  protected readonly busy = signal(false);
  protected readonly loadError = signal('');
  protected readonly decisionError = signal('');
  protected readonly notice = signal('');
  protected readonly decidedId = signal<string | null>(null);
  protected readonly columns = ['document', 'unit', 'reasons'];
  protected readonly fromReceived = this.route.snapshot.queryParamMap.get('retour') === 'pieces';
  protected readonly receivedState = this.fromReceived ? this.savedState : null;
  protected readonly edits = signal<Record<string, string>>({});
  protected readonly motif = signal('');
  protected readonly focusPage = signal<{ page: number } | null>(null);
  protected readonly original = signal<string | null>(null);
  protected readonly originalError = signal(false);
  protected readonly imageSize = signal<{ width: number; height: number } | null>(null);

  protected readonly fields = computed(() => {
    const piece = this.detail();
    if (!piece) return [];
    const groups = new Map<string, ValidationProof[]>();
    for (const [path, proof] of Object.entries(piece.preuves)) {
      const name = path.split('.', 1)[0];
      const group = groups.get(name) ?? [];
      group.push(proof);
      groups.set(name, group);
    }
    return Object.entries(piece.champs).map(([name, value]) => {
      const proofs = groups.get(name) ?? [];
      const uncertain = proofs.filter(
        (proof) =>
          proof.origine !== 'xml' && (proof.confiance == null || proof.confiance < piece.seuil),
      );
      return {
        name,
        value,
        label: fieldLabels[name] ?? name.replaceAll('_', ' '),
        text: displayValue(value),
        editable: piece.champs_modifiables.includes(name),
        zones: (uncertain.length ? uncertain : proofs).flatMap((proof) => proof.zones),
        uncertain: !proofs.length || uncertain.length > 0,
      };
    });
  });
  protected readonly highlights = computed(() =>
    this.fields()
      .filter((field) => field.uncertain)
      .flatMap((field) => field.zones),
  );
  protected readonly imageMarks = computed(() => {
    const size = this.imageSize();
    if (!size) return [];
    return this.highlights()
      .filter((zone) => zone.page === 1 && zone.unite === 'px')
      .map(({ boite: [left, top, right, bottom] }) => ({
        left: (left * 100) / size.width,
        top: (top * 100) / size.height,
        width: ((right - left) * 100) / size.width,
        height: ((bottom - top) * 100) / size.height,
      }));
  });
  protected readonly dirty = computed(() =>
    this.fields().some(
      (field) => this.edits()[field.name] !== undefined && this.edits()[field.name] !== field.text,
    ),
  );

  constructor() {
    this.destroyRef.onDestroy(() => {
      clearTimeout(this.searchDelay);
      this.request++;
      this.releaseOriginal();
    });
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.id.set(params.get('id'));
      this.page.set(this.id() ? 1 : (this.returnPosition?.page ?? 1));
      void this.load(this.page(), true, this.id() ? undefined : this.returnPosition);
    });
  }

  private initialFilter(key: string): string {
    return this.route.snapshot.queryParamMap.get(key) ?? this.returnPosition?.query[key] ?? '';
  }

  protected rememberTableScroll(table?: HTMLElement): void {
    this.tableOffset.set({ scrollTop: table?.scrollTop ?? 0, scrollLeft: table?.scrollLeft ?? 0 });
  }

  protected tableState(pieceId: string): { validationTable: ValidationTablePosition } {
    return {
      validationTable: {
        pieceId,
        page: this.page(),
        query: this.query(),
        ...this.tableOffset(),
      },
    };
  }

  protected rememberTable(pieceId: string): void {
    this.rememberTableScroll(this.tableScroll()?.nativeElement);
    this.location.replaceState(this.location.path(), '', {
      ...(this.location.getState() as object),
      ...this.tableState(pieceId),
    });
  }

  protected reason(code: string): string {
    return reasons[code] ?? code.replaceAll('_', ' ');
  }

  protected search(reference: string): void {
    const unchanged = this.reference().trim() === reference.trim();
    this.reference.set(reference);
    if (unchanged) return;
    clearTimeout(this.searchDelay);
    this.request++;
    this.page.set(1);
    this.loading.set(true);
    this.searchDelay = setTimeout(() => void this.load(), 250);
  }

  protected selectFilter(key: 'uo' | 'motif', value: string): void {
    (key === 'uo' ? this.unit : this.reviewReason).set(value);
    this.page.set(1);
    void this.load();
  }

  protected resetFilters(): void {
    if (!this.hasFilters()) return;
    this.reference.set('');
    this.unit.set('');
    this.reviewReason.set('');
    this.page.set(1);
    void this.load();
  }

  protected async load(
    page = this.page(),
    focusHeading = false,
    restore?: ValidationTablePosition,
  ): Promise<void> {
    clearTimeout(this.searchDelay);
    const version = ++this.request;
    this.loading.set(true);
    this.loadError.set('');
    this.decisionError.set('');
    this.edits.set({});
    this.motif.set('');
    this.focusPage.set(null);
    this.imageSize.set(null);
    this.originalError.set(false);
    this.releaseOriginal();
    this.detail.set(null);
    try {
      const id = this.id();
      if (id) {
        const detail = await this.api.invoke(lireValidation, { piece_id: id });
        if (version !== this.request) return;
        this.detail.set(detail);
        if (detail.type_mime.startsWith('image/')) void this.loadOriginal(id, version);
      } else {
        const { reference, uo, motif } = this.query();
        const filters = {
          reference: reference ?? undefined,
          perimetre: this.scope() || undefined,
          uo: uo ?? undefined,
          motif: motif ?? undefined,
          inclure_filtres: this.filters() ? undefined : true,
        };
        let queue: ValidationQueue;
        while (true) {
          queue = await this.api.invoke(listerValidations, { page, ...filters });
          if (version !== this.request) return;
          if (queue.filtres) {
            this.filters.set(queue.filtres);
            filters.inclure_filtres = undefined;
          }
          const lastPage = Math.max(1, queue.total_pages ?? page);
          if (page <= lastPage) break;
          page = lastPage;
        }
        this.queue.set(queue);
        this.page.set(page);
      }
      if (focusHeading || !id) {
        afterNextRender(
          () => {
            if (version !== this.request) return;
            if (!id) this.restoreTable(restore);
            if (focusHeading && !restore) this.heading()?.nativeElement.focus();
          },
          { injector: this.injector },
        );
      }
    } catch (error) {
      if (version === this.request) this.loadError.set(errorMessage(error));
    } finally {
      if (version === this.request) this.loading.set(false);
    }
  }

  private restoreTable(position?: ValidationTablePosition): void {
    const table = this.tableScroll()?.nativeElement;
    if (position) {
      const row = Array.from(
        table?.querySelectorAll<HTMLAnchorElement>('.validation-document') ?? [],
      ).find((link) => link.dataset['pieceId'] === position.pieceId);
      (row ?? this.heading()?.nativeElement)?.focus({ preventScroll: true });
    }
    if (table) {
      table.scrollTop = position?.scrollTop ?? 0;
      table.scrollLeft = position?.scrollLeft ?? 0;
    }
    this.rememberTableScroll(table);
  }

  protected edit(name: string, value: string): void {
    this.edits.update((edits) => ({ ...edits, [name]: value }));
  }

  protected locate(zones: ValidationZone[]): void {
    if (zones[0]) this.focusPage.set({ page: zones[0].page });
  }

  protected measureImage(image: HTMLImageElement): void {
    this.imageSize.set({ width: image.naturalWidth, height: image.naturalHeight });
  }

  protected async decide(decision: ValidationInput['decision']): Promise<void> {
    const piece = this.detail();
    if (!piece || this.busy()) return;
    const version = this.request;
    this.decisionError.set('');
    if ((decision === 'rejeter' || this.dirty()) && !this.motif().trim()) {
      this.decisionError.set('Indiquez le motif de la correction ou du rejet.');
      return;
    }
    this.busy.set(true);
    try {
      const corrections: Record<string, unknown> = {};
      if (decision === 'valider') {
        for (const field of this.fields()) {
          const edit = this.edits()[field.name];
          if (edit === undefined || edit === field.text) continue;
          corrections[field.name] = typeof field.value === 'string' ? edit : JSON.parse(edit);
        }
      }
      const result = await this.api.invoke(deciderValidation, {
        piece_id: piece.id,
        body: { version: piece.version, decision, corrections, motif: this.motif().trim() },
      });
      if (version !== this.request) return;
      this.notice.set(result.statut === 'rejetee' ? 'Pièce rejetée.' : 'Pièce validée.');
      this.decidedId.set(piece.id);
      if (this.fromReceived) {
        await this.router.navigate(['/pieces-recues'], {
          queryParams: { piece: piece.id },
          state: this.receivedState ?? undefined,
        });
      } else {
        await this.router.navigate(['/pieces-recues/validations'], {
          queryParams: this.query(),
          state: { validationTable: this.returnPosition },
        });
      }
    } catch (error) {
      if (version !== this.request) return;
      this.decisionError.set(
        error instanceof SyntaxError
          ? 'Vérifiez le format des champs modifiés.'
          : errorMessage(error),
      );
    } finally {
      this.busy.set(false);
    }
  }

  private async loadOriginal(id: string, version: number): Promise<void> {
    try {
      const blob = await this.api.invoke(lirePieceOriginale, { piece_id: id });
      if (version === this.request) this.original.set(URL.createObjectURL(blob));
    } catch {
      if (version === this.request) this.originalError.set(true);
    }
  }

  private releaseOriginal(): void {
    const url = this.original();
    if (url) URL.revokeObjectURL(url);
    this.original.set(null);
  }
}

function availableOptions(options: string[], selected: string): string[] {
  return selected ? Array.from(new Set([...options, selected])) : [...options];
}

function displayValue(value: unknown): string {
  return typeof value === 'string' ? value : (JSON.stringify(value) ?? '');
}

function errorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 401) return 'Votre session a expiré. Reconnectez-vous.';
    if (typeof error.error?.detail === 'string') return error.error.detail;
  }
  return 'La validation est momentanément indisponible.';
}
