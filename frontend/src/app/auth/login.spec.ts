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
            loadDiscoveryDocumentAndLogin: vi.fn(async () => connected),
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

  it('ne laisse pas démarrer l application pendant la redirection vers le fournisseur', async () => {
    setup(false);

    const pending = runInInjectionContext(TestBed.inject(EnvironmentInjector), login);
    const outcome = await Promise.race([
      pending.then(() => 'démarrée'),
      new Promise((resolve) => setTimeout(() => resolve('en attente'), 20)),
    ]);

    expect(outcome).toBe('en attente');
  });
});
