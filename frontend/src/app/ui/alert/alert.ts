import { Component, computed, input, output } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';

export const ALERT_LABELS = {
  info: 'Information',
  success: 'Succès',
  warning: 'Avertissement',
  error: 'Erreur',
} as const;

export type AlertTone = keyof typeof ALERT_LABELS;

@Component({
  selector: 'app-ui-alert',
  imports: [MatButtonModule],
  templateUrl: './alert.html',
  styleUrl: './alert.scss',
})
export class UiAlert {
  readonly tone = input<AlertTone>('info');
  readonly dismissible = input(false);
  readonly dismissed = output<void>();

  protected readonly label = computed(() => ALERT_LABELS[this.tone()]);
}
