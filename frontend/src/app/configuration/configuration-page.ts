import { NgTemplateOutlet } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { MatTabsModule } from '@angular/material/tabs';
import { ActivatedRoute } from '@angular/router';

import { Api } from '../api/api';
import { lireConfigurationEffective } from '../api/fn/configuration/lire-configuration-effective';
import { listerUnitesConsultables } from '../api/fn/configuration/lister-unites-consultables';
import { ConfigurationEffective } from '../api/models/configuration-effective';
import { Parametre } from '../api/models/parametre';
import { UiAlert } from '../ui/alert/alert';
import { UiScrollRegion } from '../ui/scroll-region/scroll-region';
import { UiSearchField } from '../ui/search-field/search-field';
import { UiViewState } from '../ui/view-state/view-state';

/**
 * Configuration effective d'une UO : valeur, fichier d'origine et verrou de chaque paramètre.
 * Lecture seule ; les droits sont vérifiés par l'API, pas ici.
 */
@Component({
  selector: 'app-configuration-page',
  imports: [
    MatFormFieldModule,
    MatSelectModule,
    MatTableModule,
    MatTabsModule,
    NgTemplateOutlet,
    UiAlert,
    UiScrollRegion,
    UiSearchField,
    UiViewState,
  ],
  templateUrl: './configuration-page.html',
  styleUrl: './configuration-page.scss',
})
export class ConfigurationPage implements OnInit {
  private readonly api = inject(Api);
  private readonly route = inject(ActivatedRoute, { optional: true });

  protected readonly parameterColumns = ['chemin', 'valeur', 'origine'];
  protected readonly units = signal<string[] | null>(null);
  protected readonly selected = signal('');
  protected readonly unitOptions = computed(() =>
    (this.units() ?? []).map((path) => {
      const separator = path.lastIndexOf('/');
      return {
        path,
        label: path.slice(separator + 1) || 'Groupe',
        parent: path.slice(0, Math.max(separator, 0)),
      };
    }),
  );
  protected readonly configuration = signal<ConfigurationEffective | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly search = signal('');
  protected readonly overrideSearch = signal('');
  private readonly parameters = computed(() => this.configuration()?.parametres ?? []);
  protected readonly appliedOverrides = computed(() =>
    this.parameters().filter((parameter) => Boolean(parameter.origine_surcharge)),
  );
  protected readonly filtered = computed(() => this.filterByPath(this.parameters(), this.search()));
  protected readonly filteredOverrides = computed(() =>
    this.filterByPath(this.appliedOverrides(), this.overrideSearch()),
  );

  private request = 0;

  ngOnInit(): void {
    void this.loadUnits();
  }

  protected retry(): void {
    if (this.loading()) return;
    if (this.units() === null) {
      void this.loadUnits();
    } else {
      void this.select(this.selected());
    }
  }

  private async loadUnits(): Promise<void> {
    this.loading.set(true);
    this.error.set('');
    try {
      const { unites } = await this.api.invoke(listerUnitesConsultables);
      this.units.set(unites);
      if (unites.length > 0) {
        const requested = this.route?.snapshot.queryParamMap.get('uo');
        await this.select(requested != null && unites.includes(requested) ? requested : unites[0]);
      } else {
        this.loading.set(false);
      }
    } catch (error) {
      this.error.set(message(error));
      this.loading.set(false);
    }
  }

  async select(unit: string): Promise<void> {
    const request = ++this.request;
    this.selected.set(unit);
    this.configuration.set(null);
    this.loading.set(true);
    this.error.set('');
    try {
      const configuration = await this.api.invoke(lireConfigurationEffective, { uo: unit });
      if (request === this.request) {
        this.configuration.set(configuration);
      }
    } catch (error) {
      if (request === this.request) {
        this.error.set(message(error));
      }
    } finally {
      if (request === this.request) {
        this.loading.set(false);
      }
    }
  }

  private filterByPath(parameters: Parametre[], search: string): Parametre[] {
    const query = search.trim().toLocaleLowerCase('fr');
    return query
      ? parameters.filter((parameter) => parameter.chemin.toLocaleLowerCase('fr').includes(query))
      : parameters;
  }

  protected display(value: unknown): string {
    return typeof value === 'string' ? value : JSON.stringify(value);
  }
}

function message(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 403) {
      return 'Cette UO est hors de votre périmètre.';
    }
    if (error.status === 401) {
      return 'Session expirée : rechargez la page pour vous reconnecter.';
    }
  }
  return 'Service indisponible, réessayez dans un instant.';
}
