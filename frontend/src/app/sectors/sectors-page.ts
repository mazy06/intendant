import { Component, Injector, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatDialog } from '@angular/material/dialog';
import { MatTabsModule } from '@angular/material/tabs';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { SectorRegister } from '../api/models/sector-register';
import { UI_MODAL_OPTIONS } from '../ui/modal/ui-modal';
import { WorkspaceSectors } from '../workspace/workspace-sectors';
import { activitySectors } from './activity-sectors';
import { SectorSettingsDialog } from './sector-settings-dialog';

@Component({
  selector: 'app-sectors-page',
  imports: [MatButtonModule, MatTabsModule, RouterLink],
  templateUrl: './sectors-page.html',
  styleUrl: './sectors-page.scss',
})
export class SectorsPage {
  private readonly route = inject(ActivatedRoute);
  private readonly dialog = inject(MatDialog);
  private readonly injector = inject(Injector);
  private readonly params = toSignal(this.route.paramMap, { requireSync: true });

  protected readonly workspace = inject(WorkspaceSectors);
  protected readonly sectors = activitySectors;
  protected readonly active = computed(
    () =>
      this.sectors.find((sector) => sector.id === this.params().get('secteur')) ?? this.sectors[0],
  );
  /** Activités métier du secteur affiché, chacune avec son menu et son écran. */
  protected readonly activities = computed<SectorRegister[]>(() => {
    const catalogue = this.workspace.catalogue();
    const transverses = this.workspace.transverses();
    return (this.workspace.profiles()[this.active().id] ?? [])
      .filter((id) => !transverses.includes(id))
      .flatMap((id) => catalogue[id] ?? []);
  });

  protected openSettings(): void {
    this.dialog.open(SectorSettingsDialog, {
      ...UI_MODAL_OPTIONS,
      width: '28rem',
      injector: this.injector,
    });
  }
}
