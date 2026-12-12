import { Signal, computed, effect, inject, untracked } from '@angular/core';

import { WorkspaceSectors } from './workspace-sectors';

/**
 * Unité choisie dans la barre latérale, à passer en `perimetre` aux listes de l'API.
 *
 * Chaîne vide hors de l'espace de travail ou sans unité choisie : tout le périmètre du compte.
 * `onChange` est appelé à chaque changement d'unité, jamais à la création.
 * À appeler dans un contexte d'injection (constructeur ou initialiseur de champ).
 */
export function workspaceScope(onChange: (scope: string) => void): Signal<string> {
  const sectors = inject(WorkspaceSectors, { optional: true });
  const scope = computed(() => sectors?.active()?.uo ?? '');
  let previous = untracked(scope);
  effect(() => {
    const current = scope();
    if (current === previous) return;
    previous = current;
    untracked(() => onChange(current));
  });
  return scope;
}

/** Vrai si `unit` est l'unité `scope` ou l'une de ses sous-unités (`scope` vide : toutes). */
export function withinScope(unit: string, scope: string): boolean {
  return !scope || unit === scope || unit.startsWith(`${scope}/`);
}
