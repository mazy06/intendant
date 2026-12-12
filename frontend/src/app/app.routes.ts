import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';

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
    title: 'Factures · Intendant',
  },
  {
    path: 'pieces-recues/validations/:id',
    loadComponent: () => import('./documents/validation-page').then((m) => m.ValidationPage),
    title: 'Valider une pièce · Intendant',
  },
  {
    path: 'pieces-recues/validations',
    loadComponent: () => import('./documents/validation-page').then((m) => m.ValidationPage),
    title: 'Validations · Intendant',
  },
  {
    path: 'validations/:id',
    redirectTo: ({ params, queryParams }) =>
      inject(Router).createUrlTree(['/pieces-recues/validations', params['id']], { queryParams }),
  },
  {
    path: 'validations',
    redirectTo: ({ queryParams }) =>
      inject(Router).createUrlTree(['/pieces-recues/validations'], { queryParams }),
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
  {
    path: 'activite/:module',
    loadComponent: () => import('./sectors/sector-register-page').then((m) => m.SectorRegisterPage),
    title: 'Activité métier · Intendant',
  },
  {
    path: 'secteurs',
    pathMatch: 'full',
    redirectTo: 'secteurs/assurance',
  },
  {
    path: 'secteurs/:secteur',
    loadComponent: () => import('./sectors/sectors-page').then((m) => m.SectorsPage),
    title: 'Secteurs et métiers · Intendant',
  },
  { path: '**', redirectTo: '' },
];
