import { DatePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatTabsModule } from '@angular/material/tabs';
import { RouterLink } from '@angular/router';

import { Api } from '../api/api';
import { exporterJournalGouvernance } from '../api/fn/gouvernance/exporter-journal-gouvernance';
import { lireArretsGouvernance } from '../api/fn/gouvernance/lire-arrets-gouvernance';
import { lireJournalGouvernance } from '../api/fn/gouvernance/lire-journal-gouvernance';
import { listerUnitesGouvernance } from '../api/fn/gouvernance/lister-unites-gouvernance';
import { modifierArretGouvernance } from '../api/fn/gouvernance/modifier-arret-gouvernance';
import { GovernanceJournal } from '../api/models/governance-journal';
import { GovernanceSwitches } from '../api/models/governance-switches';
import { ToolStatus } from '../api/models/tool-status';
import { UnitCost } from '../api/models/unit-cost';
import { UiAlert } from '../ui/alert/alert';
import { UiViewState } from '../ui/view-state/view-state';

const TOOL_LABELS: Record<ToolStatus['outil'], string> = {
  produit: 'Tous les traitements Documents',
  releve: 'Relève des sources',
  classification_llm: 'Classification par le modèle',
  extraction_llm: 'Extraction par le modèle',
  validation: 'Validation',
  brouillon_erp: 'Création des brouillons ERP et exports CSV',
  rechercher_factures: 'MCP · Recherche de factures',
  lire_facture: 'MCP · Lecture de facture',
  demander_brouillon: 'MCP · Demande de brouillon',
};

@Component({
  selector: 'app-governance-page',
  imports: [
    DatePipe,
    MatButtonModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
    MatTabsModule,
    RouterLink,
    UiAlert,
    UiViewState,
  ],
  templateUrl: './governance-page.html',
  styleUrl: './governance-page.scss',
})
export class GovernancePage implements OnInit {
  private readonly api = inject(Api);
  protected readonly euros = new Intl.NumberFormat('fr-FR', {
    style: 'currency',
    currency: 'EUR',
    maximumFractionDigits: 6,
  });

  protected readonly labels = TOOL_LABELS;
  protected readonly units = signal<UnitCost[] | null>(null);
  protected readonly month = signal('');
  protected readonly unitLoading = signal(true);
  protected readonly unitError = signal('');
  protected readonly unit = signal<string | null>(null);
  protected readonly tab = signal(0);

  protected readonly journal = signal<GovernanceJournal | null>(null);
  protected readonly auditPage = signal(1);
  protected readonly auditError = signal('');
  protected readonly exportBusy = signal(false);
  protected readonly exportError = signal('');
  protected readonly switches = signal<GovernanceSwitches | null>(null);
  protected readonly switchError = signal('');
  protected readonly pending = signal<ToolStatus | null>(null);
  protected readonly saving = signal(false);
  protected readonly feedback = signal('');

  private unitRequest = 0;
  private viewRequest = 0;

  protected readonly rows = computed(() => {
    const paths = new Map((this.units() ?? []).map((unit) => [unit.uo, unit]));
    return [...paths.values()].map((unit) => {
      let depth = 0;
      let parent = unit.parent;
      while (parent !== null) {
        depth++;
        parent = paths.get(parent)?.parent ?? null;
      }
      return { ...unit, depth, cost: Number(unit.cout_eur) };
    });
  });

  ngOnInit(): void {
    void this.loadUnits();
  }

  protected name(unit: string): string {
    return unit.split('/').at(-1) || 'Groupe';
  }

  protected async loadUnits(month = this.month()): Promise<void> {
    const request = ++this.unitRequest;
    this.unitLoading.set(true);
    this.unitError.set('');
    try {
      const result = await this.api.invoke(listerUnitesGouvernance, { mois: month || undefined });
      if (request === this.unitRequest) {
        this.units.set(result.unites);
        this.month.set(result.mois);
      }
    } catch {
      if (request === this.unitRequest)
        this.unitError.set('Les coûts et les unités sont indisponibles.');
    } finally {
      if (request === this.unitRequest) this.unitLoading.set(false);
    }
  }

  protected select(unit: string | null, tab: number): void {
    this.unit.set(unit);
    this.tab.set(tab);
    this.auditPage.set(1);
    this.pending.set(null);
    this.feedback.set('');
    void this.loadView();
  }

  protected turnPage(page: number): void {
    this.auditPage.set(page);
    void this.loadView();
  }

  protected async loadView(): Promise<void> {
    const request = ++this.viewRequest;
    const unit = this.unit();
    if (this.tab() === 1) {
      this.journal.set(null);
      this.auditError.set('');
      try {
        const journal = await this.api.invoke(lireJournalGouvernance, {
          uo: unit ?? undefined,
          page: this.auditPage(),
        });
        if (request === this.viewRequest) this.journal.set(journal);
      } catch (error) {
        if (request === this.viewRequest) this.auditError.set(this.auditMessage(error));
      }
      return;
    }
    if (this.tab() === 2) {
      this.switches.set(null);
      this.switchError.set('');
      if (unit === null) return;
      try {
        const switches = await this.api.invoke(lireArretsGouvernance, { uo: unit });
        if (request === this.viewRequest) this.switches.set(switches);
      } catch {
        if (request === this.viewRequest)
          this.switchError.set('L’état des traitements est indisponible.');
      }
    }
  }

  protected async download(): Promise<void> {
    this.exportBusy.set(true);
    this.exportError.set('');
    try {
      const blob = await this.api.invoke(exporterJournalGouvernance, {
        uo: this.unit() ?? undefined,
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'journal-intendant.jsonl';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      this.exportError.set(this.auditMessage(error));
    } finally {
      this.exportBusy.set(false);
    }
  }

  protected async apply(): Promise<void> {
    const unit = this.unit();
    const action = this.pending();
    if (unit === null || !action || this.saving()) return;

    this.saving.set(true);
    this.feedback.set('');
    try {
      await this.api.invoke(modifierArretGouvernance, {
        body: { uo: unit, outil: action.outil, suspendu: !action.suspendu },
      });
      if (unit === this.unit() && this.tab() === 2) {
        this.pending.set(null);
        await this.loadView();
        this.feedback.set('Modification enregistrée dans le journal.');
      }
    } catch {
      if (unit === this.unit() && this.tab() === 2) {
        this.feedback.set('La modification a échoué. Réessayez.');
      }
    } finally {
      this.saving.set(false);
    }
  }

  private auditMessage(error: unknown): string {
    return error instanceof HttpErrorResponse && error.status === 409
      ? 'La chaîne du journal ne peut pas être vérifiée.'
      : 'Le journal est indisponible.';
  }
}
