import { MatPaginatorHarness } from '@angular/material/paginator/testing';
import { MatRadioButtonHarness } from '@angular/material/radio/testing';
import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatSelectHarness } from '@angular/material/select/testing';
import { MatTabGroupHarness } from '@angular/material/tabs/testing';

import { DesignSystemPage } from './design-system-page';

describe('DesignSystemPage', () => {
  let fixture: ComponentFixture<DesignSystemPage>;
  let view: HTMLElement;

  beforeEach(() => {
    fixture = TestBed.createComponent(DesignSystemPage);
    fixture.detectChanges();
    view = fixture.nativeElement as HTMLElement;
  });

  afterEach(() => vi.useRealTimers());

  async function selectCategory(label: string): Promise<void> {
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const tabs = await loader.getHarness(MatTabGroupHarness);
    await tabs.selectTab({ label });
  }

  it('illustre le chargement et réactive le bouton à la fin', async () => {
    vi.useFakeTimers();
    const button = view.querySelector<HTMLButtonElement>('button[aria-busy]')!;
    button.click();
    fixture.detectChanges();

    expect(button.disabled).toBe(true);
    expect(button.getAttribute('aria-busy')).toBe('true');
    expect(view.querySelector('[role=status]')?.textContent).toContain('Chargement en cours.');

    await vi.advanceTimersByTimeAsync(1700);
    fixture.detectChanges();

    expect(button.disabled).toBe(false);
    expect(view.querySelector('[role=status]')?.textContent).toContain('Chargement terminé.');
  });

  it('affiche l’erreur du champ e-mail et permet de la corriger', async () => {
    await selectCategory('Champs et sélecteurs');
    const email = view.querySelector<HTMLInputElement>('input[type=email]')!;
    expect(view.querySelector('mat-error')?.textContent).toContain('Adresse e-mail invalide.');

    email.value = 'demo@intendant.test';
    email.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(view.querySelector('mat-error')).toBeNull();
    expect(view.textContent).toContain('Adresse valide');
  });

  it('trie les documents et distingue une recherche sans résultat', async () => {
    await selectCategory('Tableaux');
    const sort = view.querySelector<HTMLElement>('th[mat-sort-header]')!;
    sort.click();
    fixture.detectChanges();
    expect(view.querySelector('tbody tr')?.textContent).toContain('Avoir client');

    const filter = view.querySelector<HTMLInputElement>('input[type=search]')!;
    filter.value = 'sans-correspondance';
    filter.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(view.querySelector('tbody [data-state="no-results"]')?.textContent).toContain(
      'Aucun document ne correspond à la recherche.',
    );
  });

  it('illustre l’absence de données, le chargement et la récupération après une erreur', async () => {
    await selectCategory('Tableaux');
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const select = await loader.getHarness(
      MatSelectHarness.with({ selector: '[aria-labelledby~="demo-etat-tableau-label"]' }),
    );

    await select.clickOptions({ text: 'Chargement' });
    expect(view.querySelector('[data-state="loading"] [role="progressbar"]')).not.toBeNull();

    await select.clickOptions({ text: 'Vide' });
    expect(view.querySelector('[data-state="empty"]')?.textContent).toContain(
      'Aucun document à afficher.',
    );

    await select.clickOptions({ text: 'Erreur' });
    expect(view.querySelector('[data-state="error"] [role="alert"]')).not.toBeNull();
    view.querySelector<HTMLButtonElement>('[data-state="error"] button')!.click();
    fixture.detectChanges();
    expect(view.querySelector('tbody tr.mat-mdc-row')?.textContent).toContain(
      'Facture fournisseur',
    );
  });

  it('revient à la première page quand une recherche réduit les résultats', async () => {
    await selectCategory('Tableaux');
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const pagination = await loader.getHarness(MatPaginatorHarness);

    await pagination.goToNextPage();
    expect(await pagination.getRangeLabel()).toBe('4–6 sur 6');
    expect(view.querySelector('tbody tr')?.textContent).toContain('Contrat de maintenance');

    const filter = view.querySelector<HTMLInputElement>('input[type=search]')!;
    filter.value = 'Avoir';
    filter.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(await pagination.getRangeLabel()).toBe('1–1 sur 1');
    expect(view.querySelector('tbody tr')?.textContent).toContain('Avoir client');
  });

  it('permet de fermer et de réafficher une alerte', async () => {
    await selectCategory('Alertes');
    view.querySelector<HTMLButtonElement>('app-ui-alert button')?.click();
    fixture.detectChanges();
    expect(view.querySelector('app-ui-alert')).toBeNull();

    const alertSection = view.querySelector('[aria-labelledby="titre-alertes"]');
    alertSection?.querySelector<HTMLButtonElement>('button')?.click();
    fixture.detectChanges();
    expect(view.querySelector('app-ui-alert')?.textContent).toContain('Information');
  });

  it('présente les composants métier de l’Assurance, un par tâche', async () => {
    await selectCategory('Composants métier');
    for (const selector of [
      'app-ui-claim-settlement',
      'app-ui-quote-comparison',
      'app-ui-policy-amendment',
      'app-ui-certificate-check',
      'app-ui-submission-triage',
    ]) {
      expect(view.querySelector(selector), selector).not.toBeNull();
    }
  });

  it('répartit les motifs métier dans quatre onglets et conserve le filtre', async () => {
    await selectCategory('Motifs métier');
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const motifs = await loader.getHarness(
      MatTabGroupHarness.with({ selector: '.workflow-gallery' }),
    );
    const tabs = await motifs.getTabs();

    expect(await Promise.all(tabs.map((tab) => tab.getLabel()))).toEqual([
      'Rapprochement',
      'Rapport',
      'Revue',
      'Justificatifs',
    ]);

    const filter = await loader.getHarness(
      MatRadioButtonHarness.with({ label: 'À vérifier uniquement' }),
    );
    await filter.check();
    await motifs.selectTab({ label: 'Rapport' });
    expect(view.querySelector('app-ui-report-preview')).not.toBeNull();
    await motifs.selectTab({ label: 'Rapprochement' });
    expect(await filter.isChecked()).toBe(true);
    expect(view.querySelector('app-ui-reconciliation')?.textContent).not.toContain(
      'Papeterie du Canal',
    );
  });
});
