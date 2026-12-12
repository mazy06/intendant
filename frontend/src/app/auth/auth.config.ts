import { AuthConfig } from 'angular-oauth2-oidc';

/**
 * Connexion OIDC, flux « authorization code » avec PKCE, client public sans secret.
 * Démonstration : royaume Keycloak `intendant` de `docker compose` (voir ADR-0010).
 */
const runtimeConfig = (window as Window & { intendantConfig?: { issuer: string } })
  .intendantConfig;

export const authConfig: AuthConfig = {
  issuer: runtimeConfig?.issuer ?? 'http://localhost:8080/realms/intendant',
  clientId: 'intendant-web',
  responseType: 'code',
  scope: 'openid email',
  redirectUri: `${window.location.origin}/`,
  postLogoutRedirectUri: `${window.location.origin}/`,
  // HTTPS exigé sauf pour localhost (démonstration).
  requireHttps: 'remoteOnly',
  strictDiscoveryDocumentValidation: true,
  useSilentRefresh: false,
  preserveRequestedRoute: true,
  showDebugInformation: false,
};

/** Le jeton n'est envoyé qu'à l'API de la plateforme, jamais à un autre domaine. */
export const API_PREFIXES = ['/v1/'];
