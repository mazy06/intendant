import { Component, ViewEncapsulation, computed, input } from '@angular/core';

import { formatCents } from '../money';

export interface ClaimCoverage {
  readonly id: string;
  readonly label: string;
  readonly claimedCents: number;
  readonly deductibleCents: number;
  readonly ceilingCents: number;
}

interface Settlement extends ClaimCoverage {
  readonly indemnityCents: number;
  readonly note: 'Plafond atteint' | 'Sous la franchise' | null;
}

/** Règlement d'un sinistre : indemnité par garantie, franchise déduite et plafond appliqué. */
@Component({
  selector: 'app-ui-claim-settlement',
  host: { class: 'ui-workflow ui-metier' },
  styleUrls: ['../../workflow/workflow.scss', '../metiers.scss'],
  encapsulation: ViewEncapsulation.None,
  template: `
    <p class="metier-summary">
      <span
        ><strong>{{ reference() }}</strong> · {{ peril() }}</span
      >
      <span class="workflow-summary">Indemnité proposée · {{ format(totalCents()) }}</span>
    </p>
    <div class="metier-table-scroll">
      <table class="metier-table">
        <caption class="workflow-caption">
          Calcul de l’indemnité par garantie
        </caption>
        <thead>
          <tr>
            <th scope="col">Garantie</th>
            <th scope="col" class="metier-number">Réclamé</th>
            <th scope="col" class="metier-number">Franchise</th>
            <th scope="col" class="metier-number">Plafond</th>
            <th scope="col" class="metier-number">Indemnité</th>
          </tr>
        </thead>
        <tbody>
          @for (line of settlements(); track line.id) {
            <tr>
              <th scope="row">{{ line.label }}</th>
              <td class="metier-number">{{ format(line.claimedCents) }}</td>
              <td class="metier-number">{{ format(line.deductibleCents) }}</td>
              <td class="metier-number">{{ format(line.ceilingCents) }}</td>
              <td class="metier-number">
                <span class="metier-cell-stack">
                  {{ format(line.indemnityCents) }}
                  @if (line.note) {
                    <span class="ui-status ui-status-warning">{{ line.note }}</span>
                  }
                </span>
              </td>
            </tr>
          }
        </tbody>
        <tfoot>
          <tr>
            <td colspan="4">Total à régler</td>
            <td class="metier-number">{{ format(totalCents()) }}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  `,
})
export class UiClaimSettlement {
  readonly reference = input.required<string>();
  readonly peril = input.required<string>();
  readonly coverages = input.required<readonly ClaimCoverage[]>();

  protected readonly settlements = computed<Settlement[]>(() =>
    this.coverages().map((coverage) => {
      const net = coverage.claimedCents - coverage.deductibleCents;
      const indemnityCents = Math.min(Math.max(net, 0), coverage.ceilingCents);
      let note: Settlement['note'] = null;
      if (net <= 0) note = 'Sous la franchise';
      else if (net > coverage.ceilingCents) note = 'Plafond atteint';
      return { ...coverage, indemnityCents, note };
    }),
  );
  protected readonly totalCents = computed(() =>
    this.settlements().reduce((total, line) => total + line.indemnityCents, 0),
  );

  protected format(cents: number): string {
    return formatCents(cents);
  }
}
