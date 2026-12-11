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
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { Api } from '../api/api';
import { lirePieceOriginale } from '../api/fn/documents/lire-piece-originale';
import { deciderValidation } from '../api/fn/validations/decider-validation';
import { lireValidation } from '../api/fn/validations/lire-validation';
import { listerValidations } from '../api/fn/validations/lister-validations';
import { ValidationDetail } from '../api/models/validation-detail';
import { ValidationInput } from '../api/models/validation-input';
import { ValidationProof } from '../api/models/validation-proof';
import { ValidationQueue } from '../api/models/validation-queue';
import { ValidationZone } from '../api/models/validation-zone';
import { UiAlert } from '../ui/alert/alert';
import { UiViewState } from '../ui/view-state/view-state';
import { ReceivedPdfPreview } from './received-pdf-preview';
import { ReceivedXmlPreview } from './received-xml-preview';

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

@Component({
  imports: [
    RouterLink,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    UiAlert,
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
  private readonly heading = viewChild<ElementRef<HTMLHeadingElement>>('heading');
  private request = 0;

  protected readonly id = signal<string | null>(null);
  protected readonly queue = signal<ValidationQueue | null>(null);
  protected readonly detail = signal<ValidationDetail | null>(null);
  protected readonly page = signal(1);
  protected readonly loading = signal(true);
  protected readonly busy = signal(false);
  protected readonly loadError = signal('');
  protected readonly decisionError = signal('');
  protected readonly notice = signal('');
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
    inject(DestroyRef).onDestroy(() => {
      this.request++;
      this.releaseOriginal();
    });
    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.id.set(params.get('id'));
      this.page.set(1);
      void this.load();
    });
  }

  protected reason(code: string): string {
    return reasons[code] ?? code.replaceAll('_', ' ');
  }

  protected async load(page = this.page()): Promise<void> {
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
        const queue = await this.api.invoke(listerValidations, { page });
        if (version !== this.request) return;
        this.queue.set(queue);
        this.page.set(page);
      }
      afterNextRender(() => this.heading()?.nativeElement.focus(), { injector: this.injector });
    } catch (error) {
      if (version === this.request) this.loadError.set(errorMessage(error));
    } finally {
      if (version === this.request) this.loading.set(false);
    }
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
      await this.router.navigate(['/validations']);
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
