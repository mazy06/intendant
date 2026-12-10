import { OAuthStorage } from 'angular-oauth2-oidc';

/**
 * Valeurs à usage unique de la redirection PKCE : elles doivent survivre au passage par le
 * fournisseur d'identité, et la bibliothèque les efface dès l'échange du code.
 */
export const REDIRECT_KEYS: ReadonlySet<string> = new Set([
  'PKCE_verifier',
  'nonce',
  'requested_route',
]);

/**
 * Jetons (accès, identité, rafraîchissement) en mémoire seulement : jamais dans
 * localStorage ni sessionStorage, donc hors de portée d'un script injecté qui lirait le
 * stockage du navigateur. Un rechargement de page repasse par le fournisseur, dont la
 * session reconnecte l'utilisateur sans saisie.
 */
export class TokenStorage implements OAuthStorage {
  private readonly memory = new Map<string, string>();

  constructor(private readonly redirect: Storage = sessionStorage) {}

  getItem(key: string): string | null {
    return REDIRECT_KEYS.has(key) ? this.redirect.getItem(key) : (this.memory.get(key) ?? null);
  }

  setItem(key: string, value: string): void {
    if (REDIRECT_KEYS.has(key)) {
      this.redirect.setItem(key, value);
    } else {
      this.memory.set(key, value);
    }
  }

  removeItem(key: string): void {
    if (REDIRECT_KEYS.has(key)) {
      this.redirect.removeItem(key);
    } else {
      this.memory.delete(key);
    }
  }
}
