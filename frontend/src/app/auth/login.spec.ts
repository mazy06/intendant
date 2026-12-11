import { EnvironmentInjector, runInInjectionContext } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { OAuthService, OAuthStorage } from 'angular-oauth2-oidc';

import { login } from './login';
import { TokenStorage } from './token-storage';

describe('login', () => {
  let storage: TokenStorage;

  function setup(connected: boolean): void {
    sessionStorage.clear();
    storage = new TokenStorage();
    TestBed.configureTestingModule({
      providers: [
        {
          provide: OAuthService,
          useValue: {
            configure: vi.fn(),
            loadDiscoveryDocumentAndTryLogin: vi.fn(async () => connected),
            hasValidAccessToken: vi.fn(() => connected),
          },
        },
        { provide: OAuthStorage, useValue: storage },
      ],
    });
  }

  it('efface les valeurs de redirection et les paramètres de l URL une fois connecté', async () => {
    setup(true);
    storage.setItem('PKCE_verifier', 'v');
    storage.setItem('nonce', 'n');
    window.history.replaceState(null, '', '/?code=abc&state=xyz');

    await runInInjectionContext(TestBed.inject(EnvironmentInjector), login);

    expect(sessionStorage.length).toBe(0);
    expect(window.location.search).toBe('');
  });

  it("affiche l'accueil sans démarrer le flux OIDC si aucune session n'existe", async () => {
    setup(false);
    await expect(
      runInInjectionContext(TestBed.inject(EnvironmentInjector), login),
    ).resolves.toBeUndefined();
  });
});
