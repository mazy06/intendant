import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, effect, inject, linkedSignal, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectChange, MatSelectModule } from '@angular/material/select';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { Api } from '../api/api';
import { creerDossierSectoriel } from '../api/fn/configuration/creer-dossier-sectoriel';
import { listerDossiersSectoriels } from '../api/fn/configuration/lister-dossiers-sectoriels';
import { modifierEtapeDossierSectoriel } from '../api/fn/configuration/modifier-etape-dossier-sectoriel';
import { RegisterEntry } from '../api/models/register-entry';
import { RegisterPage } from '../api/models/register-page';
import { SectorRegister } from '../api/models/sector-register';
import { UiAlert } from '../ui/alert/alert';
import { UiViewState } from '../ui/view-state/view-state';
import { WorkspaceModule, WorkspaceSectors } from '../workspace/workspace-sectors';
import { ActivityOverview } from './activity-overview';

interface RegisterScope {
  module: WorkspaceModule;
  uo: string;
}

@Component({
  selector: 'app-sector-register-page',
  imports: [
    ActivityOverview,
    FormsModule,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    RouterLink,
    UiAlert,
    UiViewState,
  ],
  templateUrl: './sector-register-page.html',
  styleUrl: './sector-register-page.scss',
})
export class SectorRegisterPage {
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute);
  private readonly params = toSignal(this.route.paramMap, { requireSync: true });

  protected readonly workspace = inject(WorkspaceSectors);
  protected readonly register = computed(() =>
    this.workspace.registerFor(this.params().get('module')),
  );
  private readonly scope = computed<RegisterScope | null>(() => {
    const register = this.register();
    const unit = this.workspace.active();
    return register && unit ? { uo: unit.uo, module: register.id } : null;
  });
  protected readonly page = linkedSignal({ source: this.scope, computation: () => 1 });
  protected readonly result = linkedSignal({
    source: this.scope,
    computation: () => null as RegisterPage | null,
  });
  protected readonly adding = linkedSignal({ source: this.scope, computation: () => false });
  protected readonly reference = linkedSignal({ source: this.scope, computation: () => '' });
  protected readonly title = linkedSignal({ source: this.scope, computation: () => '' });
  protected readonly loading = signal(false);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  private request = 0;

  constructor() {
    effect(() => {
      const scope = this.scope();
      const page = this.page();
      if (scope) void this.load(scope, page);
    });
  }

  protected refresh(): void {
    const scope = this.scope();
    if (scope) void this.load(scope, this.page());
  }

  protected stageLabel(register: SectorRegister, id: string): string {
    return register.etapes.find((stage) => stage.id === id)?.libelle ?? id;
  }

  protected switchPage(next: number): void {
    this.page.update((current) => current + next);
  }

  private async load(scope: RegisterScope, page: number): Promise<void> {
    const request = ++this.request;
    this.error.set('');
    this.loading.set(true);
    try {
      const result = await this.api.invoke(listerDossiersSectoriels, { ...scope, page });
      if (request === this.request && this.scope() === scope) this.result.set(result);
    } catch (error) {
      if (request === this.request && this.scope() === scope) {
        this.result.set(null);
        this.error.set(requestError(error));
      }
    } finally {
      if (request === this.request) this.loading.set(false);
    }
  }

  protected async add(): Promise<void> {
    const scope = this.scope();
    const reference = this.reference().trim();
    const intitule = this.title().trim();
    if (!scope || !reference || !intitule || this.saving() || !this.workspace.editable()) return;
    this.saving.set(true);
    this.error.set('');
    try {
      await this.api.invoke(creerDossierSectoriel, { ...scope, body: { reference, intitule } });
      if (this.scope() !== scope) return;
      this.reference.set('');
      this.title.set('');
      this.adding.set(false);
      if (this.page() === 1) this.refresh();
      else this.page.set(1);
    } catch (error) {
      if (this.scope() === scope) this.error.set(requestError(error));
    } finally {
      this.saving.set(false);
    }
  }

  protected async move(entry: RegisterEntry, event: MatSelectChange): Promise<void> {
    const scope = this.scope();
    if (!scope || entry.etape === event.value || this.saving() || !this.workspace.editable())
      return;
    this.saving.set(true);
    this.error.set('');
    try {
      const updated = await this.api.invoke(modifierEtapeDossierSectoriel, {
        ...scope,
        dossier: entry.id,
        body: { etape: event.value, version: entry.version },
      });
      if (this.scope() !== scope) return;
      this.result.update((page) =>
        page
          ? {
              ...page,
              dossiers: page.dossiers.map((record) =>
                record.id === updated.id ? updated : record,
              ),
            }
          : null,
      );
    } catch (error) {
      if (this.scope() === scope) {
        event.source.writeValue(entry.etape);
        this.error.set(requestError(error));
      }
    } finally {
      this.saving.set(false);
    }
  }
}

function requestError(error: unknown): string {
  return error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
    ? error.error.detail
    : 'Le registre est momentanément indisponible.';
}
