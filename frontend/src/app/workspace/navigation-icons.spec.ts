import { NAVIGATION_ICONS, navigationIcon } from './navigation-icons';

describe('Icônes de navigation', () => {
  it('donne à chaque activité une icône qui lui est propre', () => {
    const icons = Object.values(NAVIGATION_ICONS);
    expect(new Set(icons).size).toBe(icons.length);
    expect(navigationIcon('facturation')).not.toBe(navigationIcon('juridique'));
    expect(navigationIcon('sinistres')).not.toBe(navigationIcon('devis'));
  });
});
