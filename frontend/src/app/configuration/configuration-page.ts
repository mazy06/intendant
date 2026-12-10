import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, inject, signal } from '@angular/core';
import { MatCardModule } from '@angular/material/card';
import { MatChipsModule } from '@angular/material/chips';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSelectModule } from '@angular/material/select';
import { MatTableModule } from '@angular/material/table';
import { MatTooltipModule } from '@angular/material/tooltip';

import { Api } from '../api/api';
import { lireConfigurationEffective } from '../api/fn/configuration/lire-configuration-effective';
import { listerUnitesConsultables } from '../api/fn/configuration/lister-unites-consultables';
import { ConfigurationEffective } from '../api/models/configuration-effective';

/**
 * Configuration effective d'une UO : valeur, fichier d'origine et verrou de chaque paramètre.
 * Lecture seule ; les droits sont vérifiés par l'API, pas ici.
 */
@Component({
  selector: 'app-configuration-page',
  imports: [
    MatCardModule,
    MatChipsModule,
    MatFormFieldModule,
    MatProgressBarModule,
    MatSelectModule,
    MatTableModule,
    MatTooltipModule,
  ],
  templateUrl: './configuration-page.html',
  styleUrl: './configuration-page.scss',
})
export class ConfigurationPage implements OnInit {
  private readonly api = inject(Api);

  protected readonly columns = ['chemin', 'valeur', 'origine', 'verrou'];
  protected readonly units = signal<string[] | null>(null);
  protected readonly selected = signal('');
  protected readonly configuration = signal<ConfigurationEffective | null>(null);
  protected readonly loading = signal(false);
  protected readonly error = signal('');

  async ngOnInit(): Promise<void> {
    try {
      const { unites } = await this.api.invoke(listerUnitesConsultables);
      this.units.set(unites);
      if (unites.length > 0) {
        await this.select(unites[0]);
      }
    } catch (error) {
      this.error.set(message(error));
    }
  }

  async select(unit: string): Promise<void> {
    this.selected.set(unit);
    this.loading.set(true);
    this.error.set('');
    try {
      this.configuration.set(await this.api.invoke(lireConfigurationEffective, { uo: unit }));
    } catch (error) {
      this.configuration.set(null);
      this.error.set(message(error));
    } finally {
      this.loading.set(false);
    }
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
