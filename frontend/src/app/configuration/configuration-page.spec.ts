import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';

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
      secret: true,
      verrouille: false,
      verrouille_par: null,
    },
    {
      chemin: 'products.documents.max_auto_amount',
      valeur: 2000,
      origine: 'overlays/exemple-deutschland/_entite.yaml',
      secret: false,
      verrouille: false,
      verrouille_par: null,
    },
    {
      chemin: 'security.audit',
      valeur: true,
      origine: 'produit/defaults.yaml',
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
    expect(rows[1].textContent).toContain('overlays/exemple-deutschland/_entite.yaml');
  });

  it('masque les secrets et signale les valeurs verrouillées', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(() => true).flush(CONFIG);
    await settle();

    const rows = (fixture.nativeElement as HTMLElement).querySelectorAll('tr.mat-mdc-row');
    expect(rows[0].textContent).toContain('secret masqué');
    expect(rows[0].textContent).not.toContain('***');
    const lock = rows[2].querySelector('.locked');
    expect(lock?.getAttribute('aria-label')).toBe('Verrouillé par produit/defaults.yaml');
    expect(rows[2].classList).toContain('locked-row');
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

  it('signale une API indisponible', async () => {
    http
      .expectOne('/v1/unites-organisationnelles')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });
    await settle();

    expect(text()).toContain('Service indisponible');
  });

  it('signale les surcharges interdites du pack', async () => {
    http.expectOne('/v1/unites-organisationnelles').flush({ unites: [DE] });
    await settle();
    http.expectOne(() => true).flush({ ...CONFIG, surcharges_interdites: 2 });
    await settle();

    expect(text()).toContain('2 surcharge(s) interdite(s)');
  });
});
