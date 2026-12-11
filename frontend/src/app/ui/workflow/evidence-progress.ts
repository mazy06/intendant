import { Component, ViewEncapsulation, computed, input, output } from '@angular/core';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatProgressBarModule } from '@angular/material/progress-bar';

const evidenceLabels = {
  collected: 'Reçu',
  missing: 'Manquant',
  requested: 'Demandé',
  verified: 'Vérifié',
} as const;

export interface EvidenceItem {
  id: string;
  label: string;
  detail: string;
  state: keyof typeof evidenceLabels;
}

@Component({
  selector: 'app-ui-evidence-progress',
  imports: [MatCheckboxModule, MatProgressBarModule],
  host: { class: 'ui-workflow' },
  styleUrl: './workflow.scss',
  encapsulation: ViewEncapsulation.None,
  template: `
    <div class="workflow-toolbar">
      <span role="status">{{ verifiedCount() }} sur {{ items().length }} vérifiés</span>
      @if (dueLabel(); as label) {
        <span class="workflow-meta"
          >Échéance · <time [attr.datetime]="dueDate()">{{ label }}</time></span
        >
      }
    </div>
    <mat-progress-bar mode="determinate" [value]="progress()" aria-label="Justificatifs vérifiés" />
    <ul class="workflow-evidence-grid">
      @for (item of items(); track item.id) {
        <li class="ui-panel workflow-sheet">
          <div class="workflow-toolbar">
            <span>{{ item.label }}</span>
            <span
              class="ui-status"
              [class.ui-status-success]="item.state === 'verified' || item.state === 'collected'"
              [class.ui-status-warning]="item.state === 'requested'"
              [class.ui-status-error]="item.state === 'missing'"
              >{{ labels[item.state] }}</span
            >
          </div>
          <p class="workflow-summary workflow-evidence-detail">{{ item.detail }}</p>
          @if (!readOnly()) {
            <mat-checkbox
              [checked]="item.state === 'verified'"
              [disabled]="item.state === 'missing' || item.state === 'requested'"
              [aria-label]="'Vérification · ' + item.label"
              (change)="verificationChanged.emit({ id: item.id, verified: $event.checked })"
              >Vérifié</mat-checkbox
            >
          }
        </li>
      } @empty {
        <li class="workflow-empty">Aucun justificatif.</li>
      }
    </ul>
  `,
})
export class UiEvidenceProgress {
  readonly items = input.required<readonly EvidenceItem[]>();
  readonly dueDate = input<string>();
  readonly dueLabel = input<string>();
  readonly readOnly = input(false);
  readonly verificationChanged = output<{ id: string; verified: boolean }>();

  protected readonly labels = evidenceLabels;
  protected readonly verifiedCount = computed(
    () => this.items().filter((item) => item.state === 'verified').length,
  );
  protected readonly progress = computed(() =>
    this.items().length ? (this.verifiedCount() / this.items().length) * 100 : 0,
  );
}
