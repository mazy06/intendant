import { BreakpointObserver } from '@angular/cdk/layout';
import { TestbedHarnessEnvironment } from '@angular/cdk/testing/testbed';
import { TestBed } from '@angular/core/testing';
import { MatMenuHarness } from '@angular/material/menu/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { Api } from '../api/api';
import { lireSecteursOrganisationnels } from '../api/fn/configuration/lire-secteurs-organisationnels';
import { lireNomProfil } from '../api/fn/profil/lire-nom-profil';
import { SectorWorkspace } from '../api/models/sector-workspace';
import { ProfileName } from './profile/profile-name';
import { Workspace } from './workspace';

describe('Workspace', () => {
  afterEach(() => {
    localStorage.removeItem('intendant.sidebar');
    sessionStorage.removeItem('intendant.sectors.activeUnit');
  });

  function render(compact: boolean, sectors?: SectorWorkspace) {
    TestBed.configureTestingModule({
      imports: [Workspace],
      providers: [
        provideRouter([]),
        {
          provide: Api,
          useValue: {
            invoke: async (fn: unknown, params?: { body?: unknown }) => {
              if (fn === lireSecteursOrganisationnels) return sectors;
              if (fn === lireNomProfil) return null;
              return params?.body ?? { jpeg: null };
            },
          },
        },
        {
          provide: BreakpointObserver,
          useValue: {
            isMatched: () => compact,
            observe: () => of({ matches: compact }),
          },
        },
      ],
    });
    const fixture = TestBed.createComponent(Workspace);
    fixture.componentRef.setInput('userName', 'Admin Local');
    fixture.detectChanges();
    return fixture;
  }

  it('propose un menu par activité métier du secteur de l’unité active', async () => {
    const unit = 'exemple-metiers/bu-assurance';
    const fixture = render(false, {
      unites: [
        {
          uo: unit,
          secteur: 'assurance',
          choix: 'assurance',
          origine: unit,
          modules: ['factures', 'connaissances', 'sinistres', 'devis', 'polices'],
        },
      ],
      modifiable: true,
      profils: {},
      transverses: [],
      catalogue: {
        sinistres: { id: 'sinistres', libelle: 'Sinistres', description: '', etapes: [] },
        devis: { id: 'devis', libelle: 'Devis', description: '', etapes: [] },
        polices: { id: 'polices', libelle: 'Polices et avenants', description: '', etapes: [] },
      },
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const view: HTMLElement = fixture.nativeElement;
    const links = Array.from(
      view.querySelectorAll('nav[aria-label="Activités métier"] a'),
      (link) => [link.getAttribute('href'), link.getAttribute('aria-label')],
    );
    expect(links).toEqual([
      ['/activite/sinistres', 'Sinistres'],
      ['/activite/devis', 'Devis'],
      ['/activite/polices', 'Polices et avenants'],
    ]);
  });

  it('regroupe les fonctions transverses, communes à toutes les unités', async () => {
    const unit = 'exemple-metiers/bu-assurance';
    const fixture = render(false, {
      unites: [
        {
          uo: unit,
          secteur: 'assurance',
          choix: 'assurance',
          origine: unit,
          modules: ['factures', 'connaissances', 'facturation', 'juridique', 'sinistres'],
        },
      ],
      modifiable: true,
      profils: {},
      transverses: ['facturation', 'ressources-humaines', 'juridique'],
      catalogue: {
        facturation: { id: 'facturation', libelle: 'Facturation', description: '', etapes: [] },
        juridique: { id: 'juridique', libelle: 'Juridique', description: '', etapes: [] },
        sinistres: { id: 'sinistres', libelle: 'Sinistres', description: '', etapes: [] },
      },
    });
    await fixture.whenStable();
    fixture.detectChanges();
    const view: HTMLElement = fixture.nativeElement;
    const links = (section: string) =>
      Array.from(view.querySelectorAll(`nav[aria-label="${section}"] a`), (link) => [
        link.getAttribute('href'),
        link.getAttribute('aria-label'),
      ]);
    expect(view.querySelector('nav[aria-label="Documents"]')).toBeNull();
    expect(links('Transverse')).toEqual([
      ['/pieces-recues', 'Factures'],
      ['/connaissances', 'Connaissances'],
      ['/activite/facturation', 'Facturation'],
      ['/activite/juridique', 'Juridique'],
    ]);
    expect(links('Activités métier')).toEqual([['/activite/sinistres', 'Sinistres']]);
    const icons = Array.from(view.querySelectorAll('nav a path'), (path) => path.getAttribute('d'));
    expect(new Set(icons).size).toBe(icons.length);
    expect(links('Organisation')).toEqual([['/secteurs', 'Secteurs et métiers']]);
  });

  it('change d’unité depuis le rail et actualise le lien métier', async () => {
    localStorage.setItem('intendant.sidebar', 'rail');
    const assurance = 'exemple-metiers/bu-assurance';
    const btp = 'exemple-metiers/bu-btp';
    const fixture = render(false, {
      unites: [
        {
          uo: assurance,
          secteur: 'assurance',
          choix: 'assurance',
          origine: assurance,
          modules: ['factures', 'sinistres'],
        },
        { uo: btp, secteur: 'btp', choix: 'btp', origine: btp, modules: ['factures', 'chantiers'] },
      ],
      modifiable: true,
      profils: {},
      transverses: [],
      catalogue: {
        sinistres: { id: 'sinistres', libelle: 'Sinistres', description: '', etapes: [] },
        chantiers: { id: 'chantiers', libelle: 'Chantiers', description: '', etapes: [] },
      },
    });
    const view: HTMLElement = fixture.nativeElement;
    await fixture.whenStable();
    const loader = TestbedHarnessEnvironment.loader(fixture);
    const selector = await loader.getHarness(
      MatMenuHarness.with({ selector: '.sidebar-unit-trigger' }),
    );
    await selector.clickItem({ text: btp });
    expect(view.querySelector('a[href="/activite/chantiers"]')).not.toBeNull();
    expect(view.querySelector('a[href="/activite/sinistres"]')).toBeNull();
    expect(view.querySelector('a[href="/pieces-recues"]')).not.toBeNull();
    expect(sessionStorage.getItem('intendant.sectors.activeUnit')).toBe(btp);
  });

  it('affiche la navigation de la console et le compte sur grand écran', () => {
    const view = render(false).nativeElement as HTMLElement;
    const linksIn = (label: string) =>
      Array.from(view.querySelectorAll(`nav[aria-label="${label}"] a`), (link) =>
        link.getAttribute('aria-label'),
      );
    expect(linksIn('Transverse')).toEqual(['Factures', 'Connaissances']);
    expect(linksIn('Organisation')).toEqual(['Secteurs et métiers']);
    expect(linksIn('Outils')).toEqual(['Configuration', 'Gouvernance', 'Design System']);
    expect(
      view.querySelector('nav[aria-label="Outils"] a[aria-label="Configuration"] svg circle'),
    ).not.toBeNull();
    expect(view.querySelector('a[href="/design-system"]')?.textContent).toContain('Design System');
    expect(view.querySelector('.session-name')?.textContent).toBe('Admin Local');
    expect(view.querySelector('.profile-button')?.getAttribute('href')).toBe('/profil');
    expect(view.querySelector('.session-avatar svg')).not.toBeNull();
    const signOut = view.querySelector('button[aria-label="Se déconnecter"]');
    expect(signOut?.textContent?.trim()).toBe('');
    expect(signOut?.querySelector('svg')).not.toBeNull();
    expect(view.querySelector('.menu-button')).toBeNull();
  });

  it('affiche la photo puis l’avatar standard si l’image est indisponible', () => {
    const fixture = render(false);
    const view = fixture.nativeElement as HTMLElement;
    fixture.componentRef.setInput('userPhoto', '/photo.png');
    fixture.detectChanges();

    const photo = view.querySelector('.session-avatar img');
    expect(photo?.getAttribute('src')).toBe('/photo.png');
    photo?.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(view.querySelector('.session-avatar img')).toBeNull();
    expect(view.querySelector('.session-avatar svg')).not.toBeNull();
  });

  it('actualise le libellé de la barre latérale quand le nom est enregistré', async () => {
    const fixture = render(false);
    const names = fixture.debugElement.injector.get(ProfileName);
    const view = fixture.nativeElement as HTMLElement;

    await names.save({ given_name: 'Aïcha', family_name: 'Ben Ali' });
    fixture.detectChanges();

    expect(view.querySelector('.session-name')?.textContent).toBe('Aïcha Ben Ali');
    expect(view.querySelector('.profile-button')?.getAttribute('aria-label')).toBe(
      'Ouvrir le profil de Aïcha Ben Ali',
    );
  });

  it('bascule directement entre les icônes et la barre complète', () => {
    const fixture = render(false);
    const view = fixture.nativeElement as HTMLElement;
    const toggle = view.querySelector<HTMLButtonElement>('.sidebar-view-button')!;
    const logo = view.querySelector('.sidebar-heading app-brand-logo svg')!;
    toggle.focus();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(logo.querySelector('use[href$="#wordmark"]')).not.toBeNull();

    toggle.click();
    fixture.detectChanges();
    expect(view.querySelector('.workspace-rail a[aria-label="Configuration"]')).not.toBeNull();
    expect(view.querySelector('.session-name')).toBeNull();
    expect(view.querySelector('.profile-button')?.getAttribute('aria-label')).toBe(
      'Ouvrir le profil de Admin Local',
    );
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(logo.querySelector('use[href$="#wordmark"]')).toBeNull();
    expect(logo.querySelector('use[href$="#core"]')).not.toBeNull();
    expect(document.activeElement).toBe(toggle);
    expect(localStorage.getItem('intendant.sidebar')).toBe('rail');

    toggle.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(logo.querySelector('use[href$="#wordmark"]')).not.toBeNull();
    expect(view.querySelector('.session-name')?.textContent).toBe('Admin Local');
    expect(localStorage.getItem('intendant.sidebar')).toBe('expanded');
  });

  it.each([
    ['rail', 'false'],
    ['hidden', 'true'],
  ])(
    'relit la préférence %s et utilise la barre complète pour une valeur obsolète',
    (mode, expanded) => {
      localStorage.setItem('intendant.sidebar', mode);
      const view = render(false).nativeElement as HTMLElement;
      expect(view.querySelector('.sidebar-view-button')?.getAttribute('aria-expanded')).toBe(
        expanded,
      );
    },
  );

  it('ouvre le tiroir mobile même si le mode icônes est mémorisé sur ordinateur', () => {
    localStorage.setItem('intendant.sidebar', 'rail');
    const fixture = render(true);
    const view = fixture.nativeElement as HTMLElement;
    const toggle = view.querySelector<HTMLButtonElement>('.menu-button')!;
    expect(toggle.getAttribute('aria-expanded')).toBe('false');

    toggle.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');

    view.querySelector<HTMLButtonElement>('.close-menu')!.click();
    fixture.detectChanges();
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
  });
});
