import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./configuration/configuration-page').then((m) => m.ConfigurationPage),
    title: 'Configuration effective — Intendant',
  },
  { path: '**', redirectTo: '' },
];
