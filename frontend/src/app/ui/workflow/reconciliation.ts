import { Component, ViewEncapsulation, computed, input, signal } from '@angular/core';
import { MatRadioModule } from '@angular/material/radio';

export interface ReconciliationRow {
  reference: string;
  supplier: string;
  invoiceCents: number;
  transactionCents: number | null;
}

const euros = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });

@Component({
  selector: 'app-ui-reconciliation',
  imports: [MatRadioModule],
  host: { class: 'ui-workflow' },
  styleUrl: './workflow.scss',
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="workflow-toolbar workflow-reconciliation-summary">
      <span class="workflow-summary">{{ matchedCount() }} sur {{ rows().length }} rapprochées</span>
      <mat-radio-group
        class="ui-choice-group"
        aria-label="Filtrer les factures"
        [value]="exceptionsOnly()"
        (change)="exceptionsOnly.set($event.value)"
      >
        <mat-radio-button [value]="false">Toutes</mat-radio-button>
        <mat-radio-button [value]="true">À vérifier uniquement</mat-radio-button>
      </mat-radio-group>
    </div>
    <ul class="workflow-list">
      @for (row of visibleRows(); track row.reference) {
        <li class="workflow-reconciliation-row">
          <div class="workflow-label">
            <span>{{ row.supplier }}</span>
            <small>{{ row.reference }}</small>
          </div>
          <div class="workflow-label">
            <small>Facture</small>
            <span class="workflow-number">{{ format(row.invoiceCents) }}</span>
          </div>
          <div class="workflow-label">
            <small>Banque</small>
            <span class="workflow-number">
              {{ row.transactionCents === null ? '—' : format(row.transactionCents) }}
            </span>
          </div>
          <span
            class="ui-status"
            [class.ui-status-success]="row.invoiceCents === row.transactionCents"
            [class.ui-status-warning]="row.transactionCents === null"
            [class.ui-status-error]="
              row.transactionCents !== null && row.invoiceCents !== row.transactionCents
            "
          >
            {{ status(row) }}
          </span>
        </li>
      } @empty {
        <li class="workflow-empty" role="status">Aucune facture à afficher.</li>
      }
    </ul>
  `,
})
export class UiReconciliation {
  readonly rows = input.required<readonly ReconciliationRow[]>();

  protected readonly exceptionsOnly = signal(false);
  protected readonly matchedCount = computed(
    () => this.rows().filter((row) => row.invoiceCents === row.transactionCents).length,
  );
  protected readonly visibleRows = computed(() =>
    this.exceptionsOnly()
      ? this.rows().filter((row) => row.invoiceCents !== row.transactionCents)
      : this.rows(),
  );

  protected format(cents: number): string {
    return euros.format(cents / 100);
  }

  protected status(row: ReconciliationRow): string {
    if (row.transactionCents === null) return 'Sans transaction';
    const difference = row.transactionCents - row.invoiceCents;
    if (difference === 0) return 'Rapprochée';
    return `Écart ${difference < 0 ? '−' : '+'}${this.format(Math.abs(difference))}`;
  }
}
