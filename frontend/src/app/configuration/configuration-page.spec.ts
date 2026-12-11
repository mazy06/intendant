import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatTabGroupHarness } from '@angular/material/tabs/testing';

import { ConfigurationEffective } from '../api/models/configuration-effective';
import { ConfigurationPage } from './configuration-page';

const DE = 'exemple-deutschland/bu-equipements';
const CONFIG: ConfigurationEffective = {
  uo: DE,
  surcharges_interdites: 0,
  parametres: [
    {
      chemin: 'connectors.erp.endpoint',
      valeur: '***',
      origine: 'overlays/exemple-deutschland/_entite.yaml',
      origine_surcharge: 'overlays/exemple-deutschland/_entite.yaml',
      secret: true,
      verrouille: false,
      verrouille_par: null,
    },
    {
      chemin: 'products.documents.max_auto_amount',
      valeur: 2000,
      origine: 'overlays/exemple-deutschland/bu-equipements.yaml',
      origine_surcharge: 'overlays/exemple-deutschland/_entite.yaml',
      secret: false,
      verrouille: false,
      verrouille_par: null,
    },
    {
      chemin: 'security.audit',
      valeur: true,
      origine: 'produit/defaults.yaml',
      origine_surcharge: null,
      secret: false,
      verrouille: true,
      verrouille_par: 'produit/defaults.yaml',
    },
  ],
};

describe('ConfigurationPage', () => {
  let fixture: ComponentFixture<ConfigurationPage>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [ConfigurationPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    fixture = TestBed.createComponent(ConfigurationPage);
    fixture.detectChanges();
  });

  afterEach(() => http.verify());

  /** Laisse finir les promesses de l'appel HTTP, puis rafraîchit l'affichage. */
  async function settle(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve));
    await fixture.whenStable();
    fixture.detectChanges();
  }

  async function selectTab(label: string | RegExp): Promise<void> {
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const tabs = await loader.getHarness(MatTabGroupHarness);
    await tabs.selectTab({ label });
  }

  function text(): string {
    return (fixture.nativeElement as HTMLElement).textContent ?? '';
  }

  it("affiche la configuration de la première UO consultable, avec l'origine de chaque valeur", async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(`/v1/configuration-effective?uo=${encodeURIComponent(DE)}`).flush(CONFIG);
    await settle();

    const rows = (fixture.nativeElement as HTMLElement).querySelectorAll('tr.mat-mdc-row');
    expect(rows.length).toBe(3);
    expect(rows[1].textContent).toContain('2000');
    expect(rows[1].textContent).toContain('overlays/exemple-deutschland/bu-equipements.yaml');
  });

  it('affiche les surcharges appliquées, leur source et masque les secrets', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(() => true).flush(CONFIG);
    await settle();

    const rows = (fixture.nativeElement as HTMLElement).querySelectorAll('tr.mat-mdc-row');
    expect(rows[0].textContent).toContain('secret masqué');
    expect(rows[0].textContent).not.toContain('***');
    expect(rows[2].textContent).not.toContain('Verrouillée');

    await selectTab('Surcharges');
    const overrideRows = (fixture.nativeElement as HTMLElement).querySelectorAll('tr.mat-mdc-row');
    expect(overrideRows).toHaveLength(2);
    expect(overrideRows[0].textContent).toContain('secret masqué');
    expect(overrideRows[0].textContent).not.toContain('***');
    expect(overrideRows[1].textContent).toContain('2000');
    expect(overrideRows[1].textContent).toContain('overlays/exemple-deutschland/_entite.yaml');
    expect(overrideRows[1].textContent).not.toContain('bu-equipements.yaml');
    expect(text()).not.toContain('security.audit');
  });

  it("explique l'absence d'UO consultable", async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [] });
    await settle();

    expect(text()).toContain("rattaché à aucune UO de l'annuaire");
  });

  it('affiche un refus de l API sans détail technique', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http
      .expectOne(() => true)
      .flush({ detail: 'UO hors de votre périmètre' }, { status: 403, statusText: 'Forbidden' });
    await settle();

    expect(text()).toContain('Cette UO est hors de votre périmètre.');
    expect(fixture.nativeElement.querySelector('table')).toBeNull();
  });

  it('affiche le chargement et permet de relancer une consultation indisponible', async () => {
    const view = fixture.nativeElement as HTMLElement;
    expect(view.querySelector('[data-state="loading"] [role="progressbar"]')).not.toBeNull();
    http
      .expectOne('/v1/unites-organisationnelles')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });
    await settle();

    expect(text()).toContain('Service indisponible');
    view.querySelector<HTMLButtonElement>('[data-state="error"] button')!.click();
    fixture.detectChanges();
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(`/v1/configuration-effective?uo=${encodeURIComponent(DE)}`).flush(CONFIG);
    await settle();
    expect(view.querySelector('[data-state="error"]')).toBeNull();
    expect(view.querySelectorAll('tr.mat-mdc-row')).toHaveLength(3);
  });

  it('signale les surcharges interdites du pack', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(() => true).flush({ ...CONFIG, surcharges_interdites: 2 });
    await settle();

    expect(text()).toContain('2 interdites');
    expect(text()).not.toContain('intendant pack validate');

    await selectTab(/^Surcharges/);
    expect(text()).toContain('2 surcharges interdites détectées');
    expect(text()).toContain('intendant pack validate');
  });

  it('affiche un état vide si aucune surcharge ne modifie les valeurs héritées', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http
      .expectOne(() => true)
      .flush({
        ...CONFIG,
        parametres: CONFIG.parametres.map((parameter) => ({
          ...parameter,
          origine_surcharge: null,
        })),
      });
    await settle();

    await selectTab('Surcharges');
    expect(text()).toContain('Aucune surcharge appliquée pour cette unité.');
    expect(fixture.nativeElement.querySelector('table')).toBeNull();
  });

  it('filtre les paramètres et signale une recherche sans résultat', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(() => true).flush(CONFIG);
    await settle();

    const element = fixture.nativeElement as HTMLElement;
    const search = element.querySelector<HTMLInputElement>('input[type=search]')!;
    search.value = 'SECURITY';
    search.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(element.querySelectorAll('tr.mat-mdc-row')).toHaveLength(1);
    expect(text()).toContain('security.audit');

    search.value = 'sans-correspondance';
    search.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(text()).toContain('Aucun paramètre ne correspond');

    await selectTab('Surcharges');
    const overrides = element.querySelector<HTMLInputElement>('input[type=search]')!;
    expect(overrides.value).toBe('');
    overrides.value = 'SECURITY';
    overrides.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(element.querySelectorAll('tr.mat-mdc-row')).toHaveLength(0);
    expect(text()).toContain('Aucune surcharge ne correspond à la recherche.');

    overrides.value = 'MAX_AUTO_AMOUNT';
    overrides.dispatchEvent(new Event('input'));
    fixture.detectChanges();
    expect(element.querySelectorAll('tr.mat-mdc-row')).toHaveLength(1);
    expect(text()).toContain('products.documents.max_auto_amount');

    await selectTab('Paramètres');
    expect(element.querySelector<HTMLInputElement>('input[type=search]')?.value).toBe(
      'sans-correspondance',
    );
    expect(text()).toContain('Aucun paramètre ne correspond');

    element.querySelector<HTMLButtonElement>('[aria-label="Effacer la recherche"]')!.click();
    fixture.detectChanges();
    const restoredSearch = element.querySelector<HTMLInputElement>('input[type=search]');
    expect(restoredSearch?.value).toBe('');
    expect(document.activeElement).toBe(restoredSearch);
    expect(element.querySelectorAll('tr.mat-mdc-row')).toHaveLength(3);
  });
});
