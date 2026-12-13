import { TestBed } from '@angular/core/testing';

import { RegisterEntry } from '../api/models/register-entry';
import { SectorRegister } from '../api/models/sector-register';
import { ActivityOverview } from './activity-overview';
import { ACTIVITY_VIEWS } from './activity-catalog';

describe('Vue de l’activité', () => {
  const stages = [
    { id: 'demande', libelle: 'Demande' },
    { id: 'en-cours', libelle: 'En cours' },
    { id: 'termine', libelle: 'Terminé' },
  ];
  const register = (id: string): SectorRegister => ({
    id: id as SectorRegister['id'],
    libelle: id,
    description: '',
    etapes: stages,
  });
  const entries: RegisterEntry[] = [
    { id: '1', reference: 'R-1', intitule: 'Premier dossier', etape: 'demande', version: 1 },
    { id: '2', reference: 'R-2', intitule: 'Deuxième dossier', etape: 'en-cours', version: 1 },
    { id: '3', reference: 'R-3', intitule: 'Troisième dossier', etape: 'en-cours', version: 1 },
  ];

  function render(module: string) {
    const fixture = TestBed.createComponent(ActivityOverview);
    fixture.componentRef.setInput('register', register(module));
    fixture.componentRef.setInput('entries', entries);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  it('suit les dossiers réels étape par étape, par défaut', () => {
    const view = render('livraisons');
    const steps = Array.from(view.querySelectorAll('app-ui-process-timeline li'), (step) =>
      step.textContent?.trim(),
    );
    expect(steps).toEqual(['Demande', 'En cours', 'Terminé']);
    const detail = view.querySelector('app-ui-process-timeline .detail')!.textContent!;
    expect(detail).toContain('En cours');
    expect(detail).toContain('2 dossiers');
    expect(detail).toContain('R-2 · R-3');
    expect(view.textContent).not.toContain('Données d’exemple');
  });

  it('présente les dossiers comme des justificatifs à réunir', () => {
    const view = render('conformite');
    const states = Array.from(
      view.querySelectorAll('app-ui-evidence-progress li .ui-status'),
      (s) => s.textContent?.trim(),
    );
    expect(states).toEqual(['Demandé', 'Reçu', 'Reçu']);
    expect(view.textContent).not.toContain('Données d’exemple');
  });

  it.each([
    ['stocks', 'app-ui-forecast-chart'],
    ['demandes-clients', 'app-ui-forecast-chart'],
    ['fournisseurs', 'app-ui-score-cards'],
    ['rapprochements', 'app-ui-reconciliation'],
    ['rapports-clients', 'app-ui-report-preview'],
    ['clotures-financieres', 'app-ui-review-summary'],
    ['sinistres', 'app-ui-claim-settlement'],
    ['devis', 'app-ui-quote-comparison'],
    ['polices', 'app-ui-policy-amendment'],
    ['attestations', 'app-ui-certificate-check'],
    ['soumissions', 'app-ui-submission-triage'],
  ])('affiche pour %s le motif %s, signalé comme exemple', (module, selector) => {
    const view = render(module);
    expect(view.querySelector(selector)).not.toBeNull();
    expect(view.textContent).toContain('Données d’exemple');
  });

  it('complète le composant de l’Assurance par le suivi des dossiers réels', () => {
    const view = render('sinistres');
    const titles = Array.from(view.querySelectorAll('h2'), (title) => title.textContent?.trim());
    expect(titles).toEqual(['Règlement du sinistre', 'Pièces des sinistres']);
    expect(view.querySelector('app-ui-evidence-progress')).not.toBeNull();
    const ids = Array.from(view.querySelectorAll('h2'), (title) => title.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('utilise chaque motif métier, chaque visuel animé et chaque composant de l’Assurance', () => {
    const kinds = new Set(
      Object.values(ACTIVITY_VIEWS).flatMap((views) => (views ?? []).map((view) => view.kind)),
    );
    expect([...kinds].sort()).toEqual([
      'amendment',
      'certificate',
      'claim',
      'evidence',
      'forecast',
      'quotes',
      'reconciliation',
      'report',
      'review',
      'scores',
      'timeline',
      'triage',
    ]);
  });
});
