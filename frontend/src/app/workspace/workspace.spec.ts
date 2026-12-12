import { BreakpointObserver } from '@angular/cdk/layout';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import { Api } from '../api/api';
import { lireNomProfil } from '../api/fn/profil/lire-nom-profil';
import { ProfileName } from './profile/profile-name';
import { Workspace } from './workspace';

describe('Workspace', () => {
  afterEach(() => localStorage.removeItem('intendant.sidebar'));

  function render(compact: boolean) {
    TestBed.configureTestingModule({
      imports: [Workspace],
      providers: [
        provideRouter([]),
        {
          provide: Api,
          useValue: {
            invoke: async (fn: unknown, params?: { body?: unknown }) =>
              fn === lireNomProfil ? null : (params?.body ?? { jpeg: null }),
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

  it('affiche la navigation de la console et le compte sur grand écran', () => {
    const view = render(false).nativeElement as HTMLElement;
    const linksIn = (label: string) =>
      Array.from(view.querySelectorAll(`nav[aria-label="${label}"] a`), (link) =>
        link.getAttribute('aria-label'),
      );
    expect(linksIn('Documents')).toEqual(['Pièces reçues', 'Validations']);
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
