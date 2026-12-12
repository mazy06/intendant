import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, input, resource, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatRadioModule } from '@angular/material/radio';
import { RouterLink } from '@angular/router';

import { Api } from '../api/api';
import { deciderNomFournisseur } from '../api/fn/documents/decider-nom-fournisseur';
import { lireContexteFournisseur } from '../api/fn/documents/lire-contexte-fournisseur';
import { lireRevueNomFournisseur } from '../api/fn/documents/lire-revue-nom-fournisseur';
import { PieceRecue } from '../api/models/piece-recue';
import { UiAlert } from '../ui/alert/alert';
import { UiViewState } from '../ui/view-state/view-state';

export function isApprovedInvoice(piece: PieceRecue): boolean {
  return (
    piece.type_document === 'facture' &&
    (piece.validation === 'automatique' ||
      piece.validation === 'validee' ||
      piece.validation === 'corrigee')
  );
}

@Component({
  selector: 'app-received-supplier-context',
  imports: [
    DatePipe,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatRadioModule,
    RouterLink,
    UiAlert,
    UiViewState,
  ],
  templateUrl: './received-supplier-context.html',
  styleUrl: './received-supplier-context.scss',
})
export class ReceivedSupplierContext {
  readonly pieceId = input.required<string>();
  protected readonly page = signal(0);
  protected readonly showPagination = signal(false);
  protected readonly activeReview = signal<string | null>(null);
  protected readonly retainedPiece = signal<string | null>(null);
  protected readonly reason = signal('');
  protected readonly saving = signal(false);
  protected readonly reviewError = signal('');

  private readonly api = inject(Api);
  protected readonly context = resource({
    params: () => (this.page() ? { piece_id: this.pieceId(), page: this.page() } : undefined),
    loader: async ({ params }) => {
      try {
        return await this.api.invoke(lireContexteFournisseur, params);
      } catch (error) {
        if (error instanceof HttpErrorResponse && error.status === 404) return null;
        throw error;
      }
    },
  });
  protected readonly reviews = computed(
    () =>
      new Map(
        (this.context.hasValue() ? (this.context.value()?.revues ?? []) : []).map((item) => [
          item.source_piece_id,
          item,
        ]),
      ),
  );
  protected readonly review = resource({
    params: () => {
      const source_id = this.activeReview();
      return source_id ? { piece_id: this.pieceId(), source_id } : undefined;
    },
    loader: ({ params }) => this.api.invoke(lireRevueNomFournisseur, params),
  });

  protected toggle(): void {
    if (this.saving()) return;
    this.openReview(null);
    this.page.set(this.page() ? 0 : 1);
    this.showPagination.set(false);
  }

  protected navigate(page: number): void {
    if (this.saving() || this.context.isLoading() || page < 1) return;
    if (page > this.page() && !this.hasNext()) return;
    this.showPagination.set(true);
    this.openReview(null);
    this.page.set(page);
  }

  protected hasNext(): boolean {
    return this.context.hasValue() && !!this.context.value()?.page_suivante;
  }

  protected openReview(source: string | null): void {
    if (this.saving()) return;
    this.reviewError.set('');
    this.retainedPiece.set(null);
    this.reason.set('');
    this.activeReview.set(source === this.activeReview() ? null : source);
  }

  protected async saveReview(event: SubmitEvent): Promise<void> {
    event.preventDefault();
    const source_id = this.activeReview();
    const review = this.review.hasValue() ? this.review.value() : null;
    const piece_retenue = this.retainedPiece();
    const motif = this.reason().trim();
    if (
      this.saving() ||
      !source_id ||
      !review?.modifiable ||
      review.decision ||
      !piece_retenue ||
      !motif
    )
      return;
    this.saving.set(true);
    this.reviewError.set('');
    try {
      await this.api.invoke(deciderNomFournisseur, {
        piece_id: this.pieceId(),
        source_id,
        body: { version: review.version, piece_retenue, motif },
      });
      this.activeReview.set(null);
      this.context.reload();
    } catch (error) {
      const status = error instanceof HttpErrorResponse ? error.status : 0;
      if (status === 404 || status === 409) {
        this.activeReview.set(null);
        this.context.reload();
        this.reviewError.set(
          'La divergence ou vos droits ont changé. Vérifiez le contexte actualisé.',
        );
      } else {
        this.reviewError.set(
          status === 423
            ? 'La validation est suspendue dans une unité concernée.'
            : 'Impossible d’enregistrer la décision. Réessayez.',
        );
      }
    } finally {
      this.saving.set(false);
    }
  }
}
