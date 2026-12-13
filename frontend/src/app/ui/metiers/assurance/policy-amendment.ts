import { Component, ViewEncapsulation, computed, input } from '@angular/core';

import { formatCents, formatDelta } from '../money';

export interface PolicyClause {
  readonly label: string;
  readonly before: string | null;
  readonly after: string | null;
}

type Change = 'Ajoutée' | 'Modifiée' | 'Retirée';

/** Ce que change un avenant : clauses ajoutées, modifiées ou retirées, et effet sur la prime. */
@Component({
  selector: 'app-ui-policy-amendment',
  host: { class: 'ui-workflow ui-metier' },
  styleUrls: ['../../workflow/workflow.scss', '../metiers.scss'],
  encapsulation: ViewEncapsulation.None,
  template: `
    <p class="metier-summary">
      <span
        ><strong>{{ policy() }}</strong> · {{ changes().length }} changement{{
          changes().length > 1 ? 's' : ''
        }}
        sur {{ clauses().length }} clauses</span
      >
      <span class="amendment-premium workflow-number">
        Prime {{ format(premiumBeforeCents()) }} → {{ format(premiumAfterCents()) }}
        <span
          class="ui-status"
          [class.ui-status-warning]="premiumDelta() > 0"
          [class.ui-status-success]="premiumDelta() < 0"
          >{{ delta(premiumDelta()) }}</span
        >
      </span>
    </p>
    <ul class="metier-list">
      @for (change of changes(); track change.label) {
        <li class="ui-panel metier-item">
          <strong>{{ change.label }}</strong>
          <span
            class="ui-status"
            [class.ui-status-success]="change.kind === 'Ajoutée'"
            [class.ui-status-warning]="change.kind === 'Modifiée'"
            [class.ui-status-error]="change.kind === 'Retirée'"
            >{{ change.kind }}</span
          >
          <div class="metier-compare">
            <div>
              <small>Police en vigueur</small>
              <span [class.metier-before]="change.before !== null">{{ change.before ?? '—' }}</span>
            </div>
            <div>
              <small>Après avenant</small>
              <span>{{ change.after ?? '—' }}</span>
            </div>
          </div>
        </li>
      } @empty {
        <li class="workflow-empty" role="status">L’avenant ne modifie aucune clause.</li>
      }
    </ul>
  `,
})
export class UiPolicyAmendment {
  readonly policy = input.required<string>();
  readonly clauses = input.required<readonly PolicyClause[]>();
  readonly premiumBeforeCents = input.required<number>();
  readonly premiumAfterCents = input.required<number>();

  protected readonly changes = computed(() =>
    this.clauses().flatMap((clause) => {
      if (clause.before === clause.after) return [];
      let kind: Change = 'Modifiée';
      if (clause.before === null) kind = 'Ajoutée';
      else if (clause.after === null) kind = 'Retirée';
      return [{ ...clause, kind }];
    }),
  );
  protected readonly premiumDelta = computed(
    () => this.premiumAfterCents() - this.premiumBeforeCents(),
  );

  protected format(cents: number): string {
    return formatCents(cents);
  }

  protected delta(cents: number): string {
    return formatDelta(cents);
  }
}
