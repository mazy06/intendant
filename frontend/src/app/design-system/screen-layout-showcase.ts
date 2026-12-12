import {
  Component,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  inject,
  signal,
  viewChild,
  viewChildren,
} from '@angular/core';
import { MatButtonModule } from '@angular/material/button';
import { MatCheckboxModule } from '@angular/material/checkbox';
import { MatRadioModule } from '@angular/material/radio';
import { MatTabsModule } from '@angular/material/tabs';

import { UiScrollRegion } from '../ui/scroll-region/scroll-region';
import { UiSearchField } from '../ui/search-field/search-field';
import { UiViewState } from '../ui/view-state/view-state';

interface PreviewDocument {
  readonly id: string;
  readonly title: string;
  readonly reference: string;
  readonly format: string;
  readonly addedOn: string;
  readonly verified: boolean;
  readonly activity: readonly string[];
}

const EXAMPLE_DOCUMENTS: readonly PreviewDocument[] = [
  {
    id: 'attestation',
    title: 'Attestation fiscale',
    reference: 'ATT-2026-014',
    format: 'PDF',
    addedOn: '12 décembre 2026',
    verified: false,
    activity: ['Attestation ajoutée le 12 décembre 2026.'],
  },
  {
    id: 'registre',
    title: 'Registre fournisseurs',
    reference: 'REG-2026-008',
    format: 'XLSX',
    addedOn: '10 décembre 2026',
    verified: true,
    activity: ['Registre ajouté le 10 décembre 2026.', 'Pièce vérifiée.'],
  },
];

@Component({
  selector: 'app-screen-layout-showcase',
  imports: [
    MatButtonModule,
    MatCheckboxModule,
    MatRadioModule,
    MatTabsModule,
    UiScrollRegion,
    UiSearchField,
    UiViewState,
  ],
  templateUrl: './screen-layout-showcase.html',
  styleUrl: './screen-layout-showcase.scss',
})
export class ScreenLayoutShowcase {
  private readonly injector = inject(Injector);
  private readonly listHeading = viewChild<ElementRef<HTMLElement>>('listHeading');
  private readonly detailHeading = viewChild<ElementRef<HTMLElement>>('detailHeading');
  private readonly documentButtons = viewChildren<ElementRef<HTMLButtonElement>>('documentButton');
  private readonly pieces = signal(EXAMPLE_DOCUMENTS);
  private readonly selectedId = signal<string | null>(null);

  protected readonly narrow = signal(false);
  protected readonly menuOpen = signal(false);
  protected readonly documentsTab = signal(true);
  protected readonly filterOpen = signal(false);
  protected readonly verifiedOnly = signal(false);
  protected readonly filter = signal('');
  protected readonly detailTab = signal(0);
  protected readonly selected = computed(() =>
    this.pieces().find((piece) => piece.id === this.selectedId()),
  );
  protected readonly activities = computed(() => this.pieces().flatMap((piece) => piece.activity));

  protected readonly documents = computed(() => {
    const query = this.filter().trim().toLocaleLowerCase('fr');
    return this.pieces().filter(
      (document) =>
        (!this.verifiedOnly() || document.verified) &&
        document.title.toLocaleLowerCase('fr').includes(query),
    );
  });

  protected openDocument(id: string): void {
    this.detailTab.set(0);
    this.selectedId.set(id);
    afterNextRender(() => this.detailHeading()?.nativeElement.focus(), { injector: this.injector });
  }

  protected backToList(): void {
    const id = this.selectedId();
    this.selectedId.set(null);
    afterNextRender(
      () => {
        const source = this.documentButtons().find(
          ({ nativeElement }) => nativeElement.dataset['documentId'] === id,
        );
        (source ?? this.listHeading())?.nativeElement.focus();
      },
      { injector: this.injector },
    );
  }

  protected toggleVerification(document: PreviewDocument): void {
    const verified = !document.verified;
    this.pieces.update((pieces) =>
      pieces.map((piece) =>
        piece.id === document.id
          ? {
              ...piece,
              verified,
              activity: [
                ...piece.activity,
                verified ? 'Pièce vérifiée.' : 'Pièce remise à vérifier.',
              ],
            }
          : piece,
      ),
    );
  }

  protected setViewport(narrow: boolean): void {
    this.narrow.set(narrow);
    this.menuOpen.set(false);
  }
}
