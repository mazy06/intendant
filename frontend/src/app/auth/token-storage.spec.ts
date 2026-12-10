import { TokenStorage } from './token-storage';

describe('TokenStorage', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it('garde les jetons en mémoire, jamais dans le stockage du navigateur', () => {
    const storage = new TokenStorage();

    for (const key of ['access_token', 'refresh_token', 'id_token', 'id_token_claims_obj']) {
      storage.setItem(key, `valeur-${key}`);
      expect(storage.getItem(key)).toBe(`valeur-${key}`);
    }

    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it('garde les valeurs de redirection PKCE en sessionStorage, le temps de la redirection', () => {
    const storage = new TokenStorage();

    storage.setItem('PKCE_verifier', 'verificateur');
    storage.setItem('nonce', 'nonce');

    expect(new TokenStorage().getItem('PKCE_verifier')).toBe('verificateur');
    storage.removeItem('PKCE_verifier');
    storage.removeItem('nonce');
    expect(sessionStorage.length).toBe(0);
  });

  it('oublie un jeton retiré et ne partage rien entre deux instances', () => {
    const storage = new TokenStorage();
    storage.setItem('access_token', 'jeton');

    expect(new TokenStorage().getItem('access_token')).toBeNull();
    storage.removeItem('access_token');
    expect(storage.getItem('access_token')).toBeNull();
  });
});
