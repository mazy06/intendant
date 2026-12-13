import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatPaginatorIntl, MatPaginatorModule, PageEvent } from '@angular/material/paginator';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatRadioModule } from '@angular/material/radio';
import { MatSelectModule } from '@angular/material/select';
import { MatSortModule, Sort } from '@angular/material/sort';
import { MatTabsModule } from '@angular/material/tabs';
import { MatTableModule } from '@angular/material/table';
import { timer } from 'rxjs';

import { ALERT_LABELS, AlertTone, UiAlert } from '../ui/alert/alert';
import { frenchPaginatorIntl } from '../ui/pagination/paginator-intl';
import { UiScrollRegion } from '../ui/scroll-region/scroll-region';
import { UiSearchField } from '../ui/search-field/search-field';
import { UiViewState } from '../ui/view-state/view-state';
import { AdvancedFieldsShowcase } from './advanced-fields-showcase';
import { BusinessShowcase } from './business-showcase';
import { InteractionShowcase } from './interaction-showcase';
import { ModalShowcase } from './modal-showcase';
import { ScreenLayoutShowcase } from './screen-layout-showcase';
import { VisualShowcase } from './visual-showcase';
import { WorkflowShowcase } from './workflow-showcase';

const BADGE_LABELS = {
  draft: 'Brouillon',
  review: 'À vérifier',
  complete: 'Terminé',
} as const;

type BadgeState = keyof typeof BADGE_LABELS;

const EXAMPLE_ROWS: readonly { title: string; status: BadgeState }[] = [
  { title: 'Facture fournisseur', status: 'complete' },
  { title: 'Bon de commande', status: 'draft' },
  { title: 'Avoir client', status: 'review' },
  { title: 'Contrat de maintenance', status: 'draft' },
  { title: 'Devis fournisseur', status: 'review' },
  { title: 'Justificatif bancaire', status: 'complete' },
];

const ALERT_MESSAGES: Record<AlertTone, string> = {
  info: 'Une nouvelle version du pack est disponible.',
  success: 'La configuration a été enregistrée.',
  warning: 'Une règle demande une validation.',
  error: 'Le service est indisponible.',
};

@Component({
  selector: 'app-design-system-page',
  imports: [
    ReactiveFormsModule,
    MatButtonModule,
    MatCheckboxModule,
    MatFormFieldModule,
    MatInputModule,
    MatPaginatorModule,
    MatProgressSpinnerModule,
    MatRadioModule,
    MatSelectModule,
    MatSortModule,
    MatTableModule,
    MatTabsModule,
    UiAlert,
    UiScrollRegion,
    UiSearchField,
    UiViewState,
    AdvancedFieldsShowcase,
    BusinessShowcase,
    InteractionShowcase,
    ModalShowcase,
    ScreenLayoutShowcase,
    VisualShowcase,
    WorkflowShowcase,
  ],
  providers: [{ provide: MatPaginatorIntl, useFactory: frenchPaginatorIntl }],
  templateUrl: './design-system-page.html',
  styleUrl: './design-system-page.scss',
})
export class DesignSystemPage {
  private readonly destroyRef = inject(DestroyRef);
  protected readonly fieldSearch = signal('facture');
  protected readonly categoryOptions = [
    { value: 'factures', label: 'Factures' },
    { value: 'avoirs', label: 'Avoirs' },
    { value: 'contrats', label: 'Contrats' },
    { value: 'archives', label: 'Archives', disabled: true },
  ];
  protected readonly selectedCategories = signal<string[]>(['factures']);
  protected readonly selectedCategoryLabels = computed(() =>
    this.categoryOptions
      .filter((option) => this.selectedCategories().includes(option.value))
      .map((option) => option.label),
  );
  protected readonly feedback = signal('');
  protected readonly loading = signal(false);
  protected readonly tableQuery = signal('');
  protected readonly pageIndex = signal(0);
  protected readonly pageSize = signal(3);
  protected readonly tableState = signal<'data' | 'loading' | 'empty' | 'error'>('data');
  protected readonly tableSort = signal<Sort>({ active: 'title', direction: '' });
  protected readonly columns = ['title', 'status'];
  protected readonly badgeOptions = Object.keys(BADGE_LABELS) as BadgeState[];
  protected readonly badge = signal<BadgeState>('review');
  protected readonly alertLabels = ALERT_LABELS;
  protected readonly alertOptions = Object.keys(ALERT_LABELS) as AlertTone[];
  protected readonly alertTone = signal<AlertTone>('info');
  protected readonly alertVisible = signal(true);
  protected readonly alertMessage = computed(() => ALERT_MESSAGES[this.alertTone()]);
  protected readonly visibleRows = computed(() => {
    if (this.tableState() === 'empty') {
      return [];
    }
    const query = this.tableQuery().trim().toLocaleLowerCase('fr');
    const rows = EXAMPLE_ROWS.filter((row) =>
      `${row.title} ${BADGE_LABELS[row.status]}`.toLocaleLowerCase('fr').includes(query),
    );
    const { direction } = this.tableSort();
    return direction
      ? rows.sort(
          (left, right) =>
            left.title.localeCompare(right.title, 'fr') * (direction === 'asc' ? 1 : -1),
        )
      : rows;
  });
  protected readonly displayedRows = computed(() => {
    const start = this.pageIndex() * this.pageSize();
    return this.visibleRows().slice(start, start + this.pageSize());
  });
  protected readonly email = new FormControl('adresse-invalide', {
    nonNullable: true,
    validators: [Validators.required, Validators.email],
  });

  constructor() {
    this.email.markAsTouched();
  }

  protected filterTable(query: string): void {
    this.tableQuery.set(query);
    this.pageIndex.set(0);
  }

  protected sortTable(sort: Sort): void {
    this.tableSort.set(sort);
    this.pageIndex.set(0);
  }

  protected changePage(event: PageEvent): void {
    this.pageIndex.set(event.pageIndex);
    this.pageSize.set(event.pageSize);
  }

  protected badgeLabel(status: BadgeState): string {
    return BADGE_LABELS[status];
  }

  protected startLoading(): void {
    this.loading.set(true);
    this.feedback.set('Chargement en cours.');
    timer(1600)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => {
        this.loading.set(false);
        this.feedback.set('Chargement terminé.');
      });
  }
}
