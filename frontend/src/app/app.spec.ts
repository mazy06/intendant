import { DeferBlockState, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { OAuthService } from 'angular-oauth2-oidc';

import { Api } from './api/api';
import { lireNomProfil } from './api/fn/profil/lire-nom-profil';
import { App } from './app';

describe('App', () => {
  const oauth = {
    getIdentityClaims: vi.fn(() => ({
      name: 'Clara Weber',
      email: 'clara.weber@exemple-industries.test',
    })),
    logOut: vi.fn(),
    hasValidAccessToken: vi.fn(() => true),
    loginUrl: 'http://localhost:8080',
    initCodeFlow: vi.fn(),
  };

  beforeEach(() => {
    oauth.hasValidAccessToken.mockReturnValue(true);
    oauth.initCodeFlow.mockClear();
    TestBed.configureTestingModule({
      imports: [App],
      providers: [
        provideRouter([]),
        { provide: OAuthService, useValue: oauth },
        {
          provide: Api,
          useValue: {
            invoke: async (fn: unknown) => (fn === lireNomProfil ? null : { jpeg: null }),
          },
        },
      ],
    });
  });

  it("affiche l'utilisateur connecté et le déconnecte", async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;

    const [workspace] = await fixture.getDeferBlocks();
    await workspace.render(DeferBlockState.Complete);
    expect(element.querySelector('.session-name')?.textContent).toBe('Clara Weber');
    expect(element.querySelector('.sidebar-footer')?.textContent).not.toContain(
      'clara.weber@exemple-industries.test',
    );
    element.querySelector<HTMLButtonElement>('[aria-label="Se déconnecter"]')?.click();
    expect(oauth.logOut).toHaveBeenCalled();
  });

  it("démarre la connexion depuis l'accueil sans monter les vues privées", () => {
    oauth.hasValidAccessToken.mockReturnValue(false);
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    const element = fixture.nativeElement as HTMLElement;

    expect(element.querySelector('router-outlet')).toBeNull();
    expect(
      element.querySelector('app-brand-logo svg[aria-label="Intendant"] use[href$="#wordmark"]'),
    ).not.toBeNull();
    expect(oauth.initCodeFlow).not.toHaveBeenCalled();
    element.querySelector('button')?.click();
    expect(oauth.initCodeFlow).toHaveBeenCalledOnce();
  });
});
