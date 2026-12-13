import { Component, computed, input } from '@angular/core';

import { RegisterEntry } from '../api/models/register-entry';
import { SectorRegister } from '../api/models/sector-register';
import { ACTIVITY_VIEWS } from './activity-catalog';
import { TIMELINE } from './activity-views';
import { ActivityPanel } from './activity-panel';

/** En tête d'un écran d'activité : ses vues métier, dans l'ordre du catalogue. */
@Component({
  selector: 'app-activity-overview',
  imports: [ActivityPanel],
  template: `
    @for (view of views(); track $index) {
      <app-activity-panel
        [view]="view"
        [register]="register()"
        [entries]="entries()"
        [headingId]="'activity-view-' + $index"
      />
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: 0.85rem;
      margin-block-end: 0.85rem;
    }
  `,
})
export class ActivityOverview {
  readonly register = input.required<SectorRegister>();
  readonly entries = input.required<readonly RegisterEntry[]>();

  protected readonly views = computed(() => ACTIVITY_VIEWS[this.register().id] ?? [TIMELINE]);
}
