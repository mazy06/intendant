import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./configuration/configuration-page').then((m) => m.ConfigurationPage),
    title: 'Intendant',
  },
  {
    path: 'pieces-recues',
    loadComponent: () =>
      import('./documents/received-pieces-page').then((m) => m.ReceivedPiecesPage),
    title: 'Pièces reçues · Intendant',
  },
  {
    path: 'validations/:id',
    loadComponent: () => import('./documents/validation-page').then((m) => m.ValidationPage),
    title: 'Valider une pièce · Intendant',
  },
  {
    path: 'validations',
    loadComponent: () => import('./documents/validation-page').then((m) => m.ValidationPage),
    title: 'Validations · Intendant',
  },
  {
    path: 'profil',
    loadComponent: () => import('./workspace/profile/profile-page').then((m) => m.ProfilePage),
    title: 'Mon profil · Intendant',
  },
  {
    path: 'design-system',
    loadComponent: () =>
      import('./design-system/design-system-page').then((m) => m.DesignSystemPage),
    title: 'Design System · Intendant',
  },
  {
    path: 'gouvernance',
    loadComponent: () => import('./governance/governance-page').then((m) => m.GovernancePage),
    title: 'Gouvernance · Intendant',
  },
  {
    path: 'connaissances',
    loadComponent: () => import('./knowledge/knowledge-page').then((m) => m.KnowledgePage),
    title: 'Connaissances · Intendant',
  },
  { path: '**', redirectTo: '' },
];
