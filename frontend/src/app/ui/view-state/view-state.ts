import { Component, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressBarModule } from '@angular/material/progress-bar';

export type ViewState = 'loading' | 'empty' | 'no-results' | 'error';

@Component({
  selector: 'app-ui-view-state',
  imports: [MatButtonModule, MatProgressBarModule],
  template: `
    <div [class.ui-panel]="!embedded()" [attr.data-state]="kind()" class="view-state">
      @if (kind() === 'loading') {
        <mat-progress-bar mode="indeterminate" [attr.aria-label]="message()" />
      }
      <div class="view-state-body">
        <p [attr.role]="kind() === 'error' ? 'alert' : 'status'">{{ message() }}</p>
        @if (actionLabel(); as label) {
          <button matButton="tonal" type="button" (click)="action.emit()">{{ label }}</button>
        }
      </div>
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .view-state {
      overflow: hidden;
      color: var(--muted);
      font-size: var(--text-control);
    }

    .view-state[data-state='error'] {
      border-color: var(--line-strong);
      color: var(--ink);
    }

    .view-state-body {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 0.4rem 0.75rem;
      padding: 0.65rem 0.8rem;
    }

    p {
      margin: 0;
      overflow-wrap: anywhere;
    }
  `,
})
export class UiViewState {
  readonly kind = input.required<ViewState>();
  readonly message = input.required<string>();
  readonly embedded = input(false);
  readonly actionLabel = input<string>();
  readonly action = output<void>();
}
