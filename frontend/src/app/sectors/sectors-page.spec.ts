import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { WorkspaceSectors } from '../workspace/workspace-sectors';
import { SectorsPage } from './sectors-page';

describe('Secteurs et métiers', () => {
  const register = (id: string, libelle: string) => ({
    id,
    libelle,
    description: `Description de ${libelle}`,
    etapes: [],
  });

  async function render() {
    const unit = {
      uo: 'exemple-france',
      choix: 'assurance',
      secteur: 'assurance',
      origine: 'exemple-france',
      modules: ['factures', 'facturation', 'juridique', 'sinistres', 'devis'],
    };
    const workspace = {
      active: signal(unit),
      editable: signal(true),
      pending: signal(false),
      error: signal(''),
      profiles: signal({
        assurance: ['factures', 'connaissances', 'facturation', 'juridique', 'sinistres', 'devis'],
      }),
      transverses: signal(['facturation', 'juridique']),
      transverseRegisters: signal([
        register('facturation', 'Facturation'),
        register('juridique', 'Juridique'),
      ]),
      catalogue: signal({
        facturation: register('facturation', 'Facturation'),
        juridique: register('juridique', 'Juridique'),
        sinistres: register('sinistres', 'Sinistres'),
        devis: register('devis', 'Devis'),
      }),
      moduleLabel: (module: string) => module,
      registerFor: (module: string) =>
        unit.modules.includes(module) ? register(module, module) : undefined,
      save: vi.fn().mockResolvedValue(undefined),
      load: vi.fn(),
    };
    TestBed.configureTestingModule({
      providers: [
        { provide: WorkspaceSectors, useValue: workspace },
        provideRouter([{ path: 'secteurs/:secteur', component: SectorsPage }]),
      ],
    });
    const harness = await RouterTestingHarness.create('/secteurs/assurance');
    await harness.fixture.whenStable();
    return { harness, workspace, view: harness.routeNativeElement! };
  }

  it('ouvre le choix du secteur dans un modal depuis l’en-tête', async () => {
    const { harness, workspace, view } = await render();
    expect(view.querySelector('#sector-settings-title')).toBeNull();
    const open = view.querySelector<HTMLButtonElement>(
      'header button[aria-label="Choisir le secteur de l’organisation"]',
    )!;
    expect(open.querySelector('svg')).not.toBeNull();
    open.click();
    await harness.fixture.whenStable();
    const dialog = document.querySelector('mat-dialog-container')!;
    expect(dialog.textContent).toContain('Secteur de l’organisation');
    expect(dialog.textContent).toContain('Unité active · exemple-france');
    expect(dialog.querySelector('mat-select')).not.toBeNull();
    expect(workspace.save).not.toHaveBeenCalled();
  });

  it('présente les activités métier du secteur, chacune avec son écran', async () => {
    const { view } = await render();
    const activities = Array.from(view.querySelectorAll('.activity-list li'), (item) => [
      item.querySelector('h4')?.textContent?.trim(),
      item.querySelector('a')?.getAttribute('href'),
    ]);
    expect(activities).toEqual([
      ['Sinistres', '/activite/sinistres'],
      ['Devis', '/activite/devis'],
    ]);
  });

  it('ouvre chaque fonction transverse depuis la page du secteur', async () => {
    const { view } = await render();
    const shared = Array.from(view.querySelectorAll('.shared-functions a'), (link) => [
      link.textContent?.trim(),
      link.getAttribute('href'),
    ]);
    expect(shared).toEqual([
      ['Facturation', '/activite/facturation'],
      ['Juridique', '/activite/juridique'],
    ]);
  });
});
