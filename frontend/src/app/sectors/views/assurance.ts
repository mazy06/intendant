import { ActivityViews, TIMELINE, evidence } from '../activity-views';

/** Assurance : un composant par tâche, suivi des dossiers réels en complément. */
export const INSURANCE_VIEWS: ActivityViews = {
  sinistres: [
    {
      kind: 'claim',
      title: 'Règlement du sinistre',
      reference: 'SIN-2026-0412',
      peril: 'Dégât des eaux · local commercial',
      coverages: [
        {
          id: 'batiment',
          label: 'Bâtiment',
          claimedCents: 1_250_000,
          deductibleCents: 50_000,
          ceilingCents: 1_000_000,
        },
        {
          id: 'mobilier',
          label: 'Mobilier et matériel',
          claimedCents: 320_000,
          deductibleCents: 50_000,
          ceilingCents: 500_000,
        },
        {
          id: 'perte',
          label: 'Perte d’exploitation',
          claimedCents: 30_000,
          deductibleCents: 50_000,
          ceilingCents: 200_000,
        },
      ],
    },
    evidence('Pièces des sinistres'),
  ],
  devis: [
    {
      kind: 'quotes',
      title: 'Comparaison des devis · multirisque entrepôt',
      coverages: ['Incendie', 'Dégât des eaux', 'Vol', 'Bris de machine', 'Perte d’exploitation'],
      quotes: [
        {
          id: 'aurore',
          insurer: 'Aurore Assurances',
          premiumCents: 420_000,
          deductibleCents: 100_000,
          covered: ['Incendie', 'Dégât des eaux', 'Vol', 'Bris de machine', 'Perte d’exploitation'],
        },
        {
          id: 'boreal',
          insurer: 'Boréal Mutuelle',
          premiumCents: 365_000,
          deductibleCents: 150_000,
          covered: ['Incendie', 'Dégât des eaux', 'Vol'],
        },
        {
          id: 'cap',
          insurer: 'Cap Risques',
          premiumCents: 398_000,
          deductibleCents: 120_000,
          covered: ['Incendie', 'Dégât des eaux', 'Vol', 'Perte d’exploitation'],
        },
      ],
    },
    TIMELINE,
  ],
  polices: [
    {
      kind: 'amendment',
      title: 'Avenant n° 3 · responsabilité civile',
      policy: 'POL-RC-2291',
      premiumBeforeCents: 480_000,
      premiumAfterCents: 515_000,
      clauses: [
        { label: 'Sites assurés', before: 'Lyon', after: 'Lyon, Grenoble' },
        { label: 'Franchise', before: '1 500 €', after: '1 500 €' },
        { label: 'Garantie pollution', before: null, after: 'Plafond 300 000 €' },
        { label: 'Exclusion amiante', before: 'Incluse', after: null },
        { label: 'Échéance', before: '1er janvier', after: '1er janvier' },
      ],
    },
    TIMELINE,
  ],
  attestations: [
    {
      kind: 'certificate',
      title: 'Contrôle avant délivrance',
      reference: 'ATT-0915 · Atelier Méridien',
      checks: [
        { label: 'Assuré', certificate: 'Atelier Méridien', policy: 'Atelier Méridien' },
        { label: 'Police', certificate: 'POL-RC-2291', policy: 'POL-RC-2291' },
        { label: 'Activité', certificate: 'Menuiserie', policy: 'Menuiserie' },
        {
          label: 'Validité',
          certificate: 'Jusqu’au 31/12/2027',
          policy: 'Jusqu’au 31/12/2026',
        },
      ],
    },
    evidence('Attestations à délivrer'),
  ],
  soumissions: [
    {
      kind: 'triage',
      title: 'Demandes à qualifier',
      submissions: [
        {
          id: 'lenoir',
          client: 'Boulangerie Lenoir',
          risk: 'Multirisque commerce',
          channel: 'formulaire',
          missing: [],
        },
        {
          id: 'morel',
          client: 'Transports Morel',
          risk: 'Flotte automobile',
          channel: 'courtier',
          missing: ['Relevé de sinistralité'],
        },
        {
          id: 'aubry',
          client: 'Cabinet Aubry',
          risk: 'RC professionnelle',
          channel: 'email',
          missing: ['Chiffre d’affaires', 'Effectif'],
        },
        {
          id: 'vallee',
          client: 'Charpentes Vallée',
          risk: 'Décennale',
          channel: 'courtier',
          missing: [],
        },
      ],
    },
    TIMELINE,
  ],
};
