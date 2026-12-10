import { inject } from '@angular/core';
import { OAuthService, OAuthStorage } from 'angular-oauth2-oidc';

import { authConfig } from './auth.config';
import { REDIRECT_KEYS } from './token-storage';

/**
 * Connexion avant tout affichage. Sans session, redirection vers le fournisseur : l'application
 * reste en attente pour n'appeler l'API qu'une fois connectée. Au retour, les valeurs à usage
 * unique de la redirection sont effacées et l'URL nettoyée des paramètres de l'échange.
 */
export async function login(): Promise<void> {
  const oauth = inject(OAuthService);
  const storage = inject(OAuthStorage);
  oauth.configure(authConfig);
  const connected = await oauth.loadDiscoveryDocumentAndLogin();
  if (!connected) {
    return new Promise<void>(() => undefined);
  }
  for (const key of REDIRECT_KEYS) {
    storage.removeItem(key);
  }
  window.history.replaceState(null, '', window.location.pathname);
}
