import { Component } from '@angular/core';
import { MatTabsModule } from '@angular/material/tabs';

import { ActivityView } from '../sectors/activity-views';
import { INSURANCE_VIEWS } from '../sectors/views/assurance';
import { UiCertificateCheck } from '../ui/metiers/assurance/certificate-check';
import { UiClaimSettlement } from '../ui/metiers/assurance/claim-settlement';
import { UiPolicyAmendment } from '../ui/metiers/assurance/policy-amendment';
import { UiQuoteComparison } from '../ui/metiers/assurance/quote-comparison';
import { UiSubmissionTriage } from '../ui/metiers/assurance/submission-triage';

type Kind = ActivityView['kind'];

/** Premier exemple d'un composant métier dans le catalogue de l'Assurance. */
function sample<K extends Kind>(kind: K): Extract<ActivityView, { kind: K }> {
  const view = Object.values(INSURANCE_VIEWS)
    .flatMap((views) => views ?? [])
    .find((candidate): candidate is Extract<ActivityView, { kind: K }> => candidate.kind === kind);
  if (!view) throw new Error(`Exemple « ${kind} » absent du catalogue de l’Assurance.`);
  return view;
}

/** Composants propres aux tâches d'un secteur, avec les données d'exemple de ses écrans. */
@Component({
  selector: 'app-business-showcase',
  imports: [
    MatTabsModule,
    UiCertificateCheck,
    UiClaimSettlement,
    UiPolicyAmendment,
    UiQuoteComparison,
    UiSubmissionTriage,
  ],
  templateUrl: './business-showcase.html',
  styleUrl: './workflow-showcase.scss',
})
export class BusinessShowcase {
  protected readonly claim = sample('claim');
  protected readonly quotes = sample('quotes');
  protected readonly amendment = sample('amendment');
  protected readonly certificate = sample('certificate');
  protected readonly triage = sample('triage');
}
