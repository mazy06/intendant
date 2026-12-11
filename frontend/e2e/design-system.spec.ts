import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  const password = process.env['INTENDANT_E2E_PASSWORD'];
  if (!password) throw new Error('Renseignez INTENDANT_E2E_PASSWORD pour le compte local de test.');

  await page.goto('/design-system');
  await page.getByRole('button', { name: 'Se connecter' }).click();
  await page.waitForURL(
    (url) =>
      url.origin === 'http://localhost:8080' && url.pathname.startsWith('/realms/intendant/'),
  );
  await page
    .getByRole('textbox', { name: /Nom d'utilisateur ou courriel/ })
    .fill(process.env['INTENDANT_E2E_USER'] ?? 'admin@intendant.test');
  await page.getByLabel('Mot de passe', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Connexion', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Design System', exact: true })).toBeVisible();
});

test('vue large : ouvrir une pièce, la vérifier et revenir à la liste filtrée', async ({
  page,
}) => {
  await page.getByRole('tab', { name: 'Gabarit d’écran', exact: true }).click();
  const preview = page.getByRole('region', { name: 'Contenu de l’écran de démonstration' });
  await expect(page.getByRole('radio', { name: 'Large', exact: true })).toBeChecked();
  await preview.getByRole('button', { name: 'Filtrer', exact: true }).click();
  const query = preview.getByRole('searchbox', { name: 'Nom du document' });
  await query.fill('attestation');

  const row = preview.getByRole('button', { name: /Attestation fiscale/ });
  await row.press('Enter');
  const title = preview.getByRole('heading', { name: 'Attestation fiscale', exact: true });
  const verify = preview.getByRole('button', { name: 'Marquer comme vérifiée', exact: true });
  await expect(title).toBeFocused();
  await expect(preview.getByRole('status')).toHaveText('À vérifier');
  const heading = (await title.boundingBox())!;
  const action = (await verify.boundingBox())!;
  expect(action.x).toBeGreaterThan(heading.x + heading.width);
  expect(action.y).toBeLessThan(heading.y + heading.height);

  await verify.click();
  await expect(preview.getByRole('status')).toHaveText('Vérifiée');
  await preview.getByRole('button', { name: 'Voir l’activité', exact: true }).click();
  await expect(preview.getByRole('list', { name: 'Activité de la pièce' })).toContainText(
    'Pièce vérifiée.',
  );
  await preview.getByRole('button', { name: 'Retour aux pièces', exact: true }).press('Enter');
  await expect(query).toHaveValue('attestation');
  await expect(row).toBeFocused();
  await expect(row).toContainText('Vérifiée');
});

test('vue étroite : conserver la fiche, placer les actions sous le titre et revenir', async ({
  page,
}) => {
  await page.getByRole('tab', { name: 'Gabarit d’écran', exact: true }).click();
  const layout = page.getByRole('region', { name: 'Gabarit d’écran de travail' });
  const preview = layout.getByRole('region', { name: 'Contenu de l’écran de démonstration' });
  const row = preview.getByRole('button', { name: /Registre fournisseurs/ });
  await row.click();
  await layout.getByText('Étroit', { exact: true }).click();
  await expect(layout.getByRole('radio', { name: 'Étroit', exact: true })).toBeChecked();

  const title = preview.getByRole('heading', { name: 'Registre fournisseurs', exact: true });
  const reopen = preview.getByRole('button', { name: 'Remettre à vérifier', exact: true });
  await expect(title).toBeVisible();
  const heading = (await title.boundingBox())!;
  expect((await reopen.boundingBox())!.y).toBeGreaterThan(heading.y + heading.height);

  const drawer = layout.getByRole('button', { name: 'Menu', exact: true });
  await drawer.click();
  await expect(layout.getByRole('list', { name: 'Exemple de navigation' })).toBeVisible();
  await layout.getByRole('button', { name: 'Fermer', exact: true }).click();
  await expect(layout.getByRole('list', { name: 'Exemple de navigation' })).toBeHidden();
  await expect(drawer).toHaveAttribute('aria-expanded', 'false');

  await reopen.click();
  await expect(preview.getByRole('status')).toHaveText('À vérifier');
  await preview.getByRole('button', { name: 'Retour aux pièces', exact: true }).click();
  await expect(row).toBeFocused();
  await expect(row).toContainText('À vérifier');
});

test('les flèches déplacent le focus des onglets et Tab atteint le bouton principal', async ({
  page,
}) => {
  const buttons = page.getByRole('tab', { name: 'Boutons', exact: true });
  const fields = page.getByRole('tab', { name: 'Champs et sélecteurs', exact: true });
  await buttons.press('ArrowRight');
  await expect(fields).toBeFocused();
  await expect(fields).toHaveCSS('outline-style', 'solid');
  await expect(fields).toHaveCSS('outline-width', '2px');
  await expect(buttons).toHaveAttribute('aria-selected', 'true');

  await page.keyboard.press('Enter');
  await expect(fields).toHaveAttribute('aria-selected', 'true');
  await page.keyboard.press('ArrowLeft');
  await expect(buttons).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(buttons).toHaveAttribute('aria-selected', 'true');
  const primary = page.getByRole('button', { name: 'Principal', exact: true });
  await expect(primary).toBeVisible();
  await page.keyboard.press('Tab');
  await expect(primary).toBeFocused();
  await expect(primary).toHaveCSS('outline-style', 'solid');
  await expect(primary).toHaveCSS('outline-width', '2px');
});

test('Échap ferme le menu d’actions et rend le focus à son bouton', async ({ page }) => {
  await page.getByRole('tab', { name: 'Interactions', exact: true }).click();
  const trigger = page.getByRole('button', { name: 'Menu d’actions', exact: true });
  await trigger.press('Enter');
  const menu = page.getByRole('menu');
  await expect(menu.getByRole('menuitem', { name: 'Voir les détails' })).toBeFocused();
  await page.keyboard.press('ArrowDown');
  await expect(menu.getByRole('menuitem', { name: 'Afficher une notification' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu', { includeHidden: true })).toHaveCount(0);
  await expect(trigger).toHaveAttribute('aria-expanded', 'false');
  await expect(trigger).toBeFocused();
});

test('Échap ferme le sélecteur sans valider l’option en surbrillance', async ({ page }) => {
  await page.getByRole('tab', { name: 'Champs et sélecteurs', exact: true }).click();
  const select = page.getByRole('combobox', { name: 'Unité organisationnelle', exact: true });
  await expect(select).toContainText('Exemple France');
  await select.press('Enter');
  const list = page.getByRole('listbox', { name: 'Unité organisationnelle', exact: true });
  await expect(list).toBeVisible();
  await page.keyboard.press('ArrowDown');
  const nextId = await list.getByRole('option', { name: 'Exemple Deutschland' }).getAttribute('id');
  expect(nextId).toBeTruthy();
  await expect(select).toHaveAttribute('aria-activedescendant', nextId!);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('listbox', { includeHidden: true })).toHaveCount(0);
  await expect(select).toBeFocused();
  await expect(select).toContainText('Exemple France');
});

test('une modale de formulaire retient le focus et se ferme avec Échap', async ({ page }) => {
  await page.getByRole('tab', { name: 'Modales', exact: true }).click();
  const trigger = page.getByRole('button', { name: 'Formulaire', exact: true });
  await trigger.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Renommer le dossier', exact: true });
  const input = dialog.getByRole('textbox', { name: 'Nom du dossier', exact: true });
  await expect(input).toBeFocused();
  await input.fill('Dossier de test');
  await page.keyboard.press('Shift+Tab');
  await expect(dialog.getByRole('button', { name: 'Enregistrer', exact: true })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(input).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { includeHidden: true })).toHaveCount(0);
  await expect(trigger).toBeFocused();
  await expect(page.getByText('Dossier renommé', { exact: false })).toBeHidden();
});

test('en mouvement réduit, Fermer rend le focus au déclencheur de la modale', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.getByRole('tab', { name: 'Modales', exact: true }).click();
  const trigger = page.getByRole('button', { name: 'Information', exact: true });
  await trigger.click();
  const dialog = page.getByRole('dialog', { name: 'Détails du contrôle', exact: true });
  await expect(dialog.locator('.mat-mdc-dialog-surface')).toHaveCSS('transition-duration', '0s');
  await dialog.getByRole('button', { name: 'Fermer', exact: true }).click();
  await expect(page.getByRole('dialog', { includeHidden: true })).toHaveCount(0);
  await expect(trigger).toBeFocused();
});
