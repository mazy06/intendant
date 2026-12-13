import { Component, ViewEncapsulation, computed, input, output, signal } from '@angular/core';

import { formatCents } from '../money';

export interface InsuranceQuote {
  readonly id: string;
  readonly insurer: string;
  readonly premiumCents: number;
  readonly deductibleCents: number;
  readonly covered: readonly string[];
}

/** Comparaison des devis d'assureurs : prime, franchise et garanties, côte à côte. */
@Component({
  selector: 'app-ui-quote-comparison',
  host: { class: 'ui-workflow ui-metier' },
  styleUrls: ['../../workflow/workflow.scss', '../metiers.scss'],
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="metier-table-scroll">
      <table class="metier-table">
        <caption class="workflow-caption">
          Garanties proposées par assureur
        </caption>
        <thead>
          <tr>
            <th scope="col">Garantie</th>
            @for (quote of quotes(); track quote.id) {
              <th scope="col" [attr.aria-current]="quote.id === chosen() ? 'true' : null">
                <span class="metier-cell-stack">
                  {{ quote.insurer }}
                  @if (quote.id === cheapest()) {
                    <span class="ui-status ui-status-success">Moins cher</span>
                  }
                </span>
              </th>
            }
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Prime annuelle</th>
            @for (quote of quotes(); track quote.id) {
              <td class="workflow-number">{{ format(quote.premiumCents) }}</td>
            }
          </tr>
          <tr>
            <th scope="row">Franchise</th>
            @for (quote of quotes(); track quote.id) {
              <td class="workflow-number">{{ format(quote.deductibleCents) }}</td>
            }
          </tr>
          @for (coverage of coverages(); track coverage) {
            <tr>
              <th scope="row">{{ coverage }}</th>
              @for (quote of quotes(); track quote.id) {
                <td>
                  @if (quote.covered.includes(coverage)) {
                    <span class="ui-status ui-status-success">Couvert</span>
                  } @else {
                    <span class="ui-status ui-status-error">Non couvert</span>
                  }
                </td>
              }
            </tr>
          }
        </tbody>
        <tfoot>
          <tr>
            <td></td>
            @for (quote of quotes(); track quote.id) {
              <td>
                <button
                  type="button"
                  class="ui-status"
                  [class.ui-status-strong]="quote.id === chosen()"
                  [attr.aria-label]="'Retenir ' + quote.insurer"
                  [attr.aria-pressed]="quote.id === chosen()"
                  (click)="choose(quote.id)"
                >
                  {{ quote.id === chosen() ? 'Retenu' : 'Retenir' }}
                </button>
              </td>
            }
          </tr>
        </tfoot>
      </table>
    </div>
  `,
})
export class UiQuoteComparison {
  readonly quotes = input.required<readonly InsuranceQuote[]>();
  readonly coverages = input.required<readonly string[]>();
  readonly selected = output<string>();

  protected readonly chosen = signal<string | null>(null);
  protected readonly cheapest = computed(
    () =>
      this.quotes().reduce<InsuranceQuote | undefined>(
        (best, quote) => (!best || quote.premiumCents < best.premiumCents ? quote : best),
        undefined,
      )?.id,
  );

  protected choose(id: string): void {
    this.chosen.set(id);
    this.selected.emit(id);
  }

  protected format(cents: number): string {
    return formatCents(cents);
  }
}
