import { inject } from '@angular/core';
import { OAuthService, OAuthStorage } from 'angular-oauth2-oidc';

import { authConfig } from './auth.config';
import { REDIRECT_KEYS } from './token-storage';

/** Termine un éventuel échange PKCE avant d'afficher l'espace authentifié. */
export async function login(): Promise<void> {
  const oauth = inject(OAuthService);
  const storage = inject(OAuthStorage);
  oauth.configure(authConfig);
  try {
    await oauth.loadDiscoveryDocumentAndTryLogin();
  } catch {
    // L'écran de connexion reste accessible et permet de réessayer la découverte.
    return;
  }
  if (oauth.hasValidAccessToken()) {
    for (const key of REDIRECT_KEYS) {
      storage.removeItem(key);
    }
    window.history.replaceState(null, '', window.location.pathname);
  }
}
