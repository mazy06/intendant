import { DOCUMENT, computed, inject, Injectable, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';

import { Api } from '../api/api';
import { lireSecteursOrganisationnels } from '../api/fn/configuration/lire-secteurs-organisationnels';
import { modifierSecteurOrganisationnel } from '../api/fn/configuration/modifier-secteur-organisationnel';
import { SectorRegister } from '../api/models/sector-register';
import { SectorWorkspace } from '../api/models/sector-workspace';
import { UnitSector } from '../api/models/unit-sector';

export type WorkspaceModule = UnitSector['modules'][number];

const ACTIVE_UNIT = 'intendant.sectors.activeUnit';

@Injectable()
export class WorkspaceSectors {
  private readonly api = inject(Api);
  private readonly browser = inject(DOCUMENT).defaultView;
  private readonly requestedUnit = signal(this.rememberedUnit());
  private readonly response = signal<SectorWorkspace | null>(null);

  readonly pending = signal(false);
  readonly error = signal('');
  readonly units = computed(() => this.response()?.unites ?? []);
  readonly editable = computed(() => this.response()?.modifiable ?? false);
  readonly profiles = computed(() => this.response()?.profils ?? {});
  readonly catalogue = computed(() => this.response()?.catalogue ?? {});
  readonly active = computed(
    () => this.units().find((unit) => unit.uo === this.requestedUnit()) ?? this.units()[0],
  );
  /** Fonctions communes à toutes les unités (facturation, RH, SI…), quel que soit le secteur. */
  readonly transverses = computed<readonly string[]>(() => this.response()?.transverses ?? []);
  private readonly activeRegisters = computed(() => {
    const catalogue = this.catalogue();
    return (this.active()?.modules ?? []).flatMap((id) => catalogue[id] ?? []);
  });
  /** Fonctions transverses ouvertes dans l'unité active : un menu chacune. */
  readonly transverseRegisters = computed(() =>
    this.activeRegisters().filter((register) => this.transverses().includes(register.id)),
  );
  /** Activités métier propres au secteur de l'unité active : un menu chacune. */
  readonly registers = computed(() =>
    this.activeRegisters().filter((register) => !this.transverses().includes(register.id)),
  );

  registerFor(module: string | null): SectorRegister | undefined {
    return this.activeRegisters().find((register) => register.id === module);
  }

  moduleLabel(module: WorkspaceModule): string {
    if (module === 'factures') return 'Factures';
    if (module === 'connaissances') return 'Connaissances';
    return this.catalogue()[module]?.libelle ?? module;
  }

  enabled(module: WorkspaceModule): boolean {
    return this.active()?.modules.includes(module) ?? true;
  }

  select(unit: string): void {
    if (!this.units().some((entry) => entry.uo === unit)) return;
    this.requestedUnit.set(unit);
    try {
      this.browser?.sessionStorage.setItem(ACTIVE_UNIT, unit);
    } catch {
      // Le choix reste disponible pendant la navigation.
    }
  }

  async load(): Promise<void> {
    if (!this.response()) await this.request(() => this.api.invoke(lireSecteursOrganisationnels));
  }

  async save(unit: string, sector: string | null): Promise<void> {
    await this.request(() =>
      this.api.invoke(modifierSecteurOrganisationnel, { uo: unit, body: { secteur: sector } }),
    );
  }

  private async request(action: () => Promise<SectorWorkspace>): Promise<void> {
    if (this.pending()) return;
    this.pending.set(true);
    this.error.set('');
    try {
      this.response.set(await action());
    } catch (error) {
      this.error.set(
        error instanceof HttpErrorResponse && typeof error.error?.detail === 'string'
          ? error.error.detail
          : 'La configuration des secteurs est indisponible.',
      );
    } finally {
      this.pending.set(false);
    }
  }

  private rememberedUnit(): string | null {
    try {
      return this.browser?.sessionStorage.getItem(ACTIVE_UNIT) ?? null;
    } catch {
      return null;
    }
  }
}
