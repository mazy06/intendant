interface Occupation {
  readonly name: string;
  readonly duties: string;
}

interface ActivitySector {
  readonly id: string;
  readonly name: string;
  readonly description: string;
  readonly icon: string;
  readonly occupations: readonly Occupation[];
}

export const activitySectors: readonly [ActivitySector, ...ActivitySector[]] = [
  {
    id: 'assurance',
    name: 'Assurance',
    description:
      'De l’évaluation du risque au règlement des sinistres, en passant par la gestion des contrats.',
    icon: 'M12 2.5c2.8 2 5.4 2.9 8 3.3v5.3c0 4.7-2.8 8.2-8 10.4-5.2-2.2-8-5.7-8-10.4V5.8c2.6-.4 5.2-1.3 8-3.3ZM8.5 12l2.2 2.2 4.8-4.8',
    occupations: [
      {
        name: 'Souscripteur',
        duties: 'Évalue les risques et détermine les garanties et conditions proposées.',
      },
      {
        name: 'Gestionnaire de contrats',
        duties: 'Suit les souscriptions, les avenants et les renouvellements.',
      },
      {
        name: 'Gestionnaire de sinistres',
        duties: 'Instruit les déclarations, collecte les justificatifs et prépare les règlements.',
      },
      { name: 'Actuaire', duties: 'Modélise les risques et estime les primes et les provisions.' },
      {
        name: 'Chargé de conformité assurance',
        duties: 'Suit les obligations et documente les contrôles du portefeuille.',
      },
    ],
  },
  {
    id: 'approvisionnement',
    name: 'Chaîne d’approvisionnement',
    description:
      'Des prévisions de demande à la livraison, avec le suivi des achats, des stocks et des fournisseurs.',
    icon: 'M3 5h12v12H3zm12 4h3.5l2.5 3.5V17h-6m0-4h5.5M7 17a2 2 0 1 0 4 0m5 0a2 2 0 1 0 4 0',
    occupations: [
      {
        name: 'Acheteur',
        duties: 'Sélectionne les fournisseurs et négocie les prix et les conditions.',
      },
      {
        name: 'Planificateur de la demande',
        duties: 'Ajuste les prévisions selon les ventes, les capacités et les délais.',
      },
      {
        name: 'Approvisionneur',
        duties: 'Lance les commandes et suit les confirmations et les retards.',
      },
      {
        name: 'Gestionnaire de stocks',
        duties: 'Suit les niveaux de stock, les mouvements et les écarts d’inventaire.',
      },
      {
        name: 'Coordinateur transport',
        duties: 'Organise les expéditions et suit les livraisons et leurs incidents.',
      },
    ],
  },
  {
    id: 'agences-services',
    name: 'Agences et services',
    description:
      'Du cadrage de la mission à la livraison, avec le suivi des clients, des équipes et de la rentabilité.',
    icon: 'M4 7h16a1 1 0 0 1 1 1v11H3V8a1 1 0 0 1 1-1Zm4 0V4h8v3M3 11c5.6 3.4 12.4 3.4 18 0m-10 2h2',
    occupations: [
      {
        name: 'Responsable de compte',
        duties: 'Suit la relation client, les engagements et les renouvellements.',
      },
      {
        name: 'Chef de projet',
        duties: 'Cadre les livrables et coordonne le planning, le budget et les validations.',
      },
      {
        name: 'Responsable des ressources',
        duties: 'Répartit les missions selon les compétences et la disponibilité.',
      },
      {
        name: 'Responsable de production',
        duties: 'Organise la réalisation et vérifie la qualité des livrables.',
      },
      {
        name: 'Contrôleur de gestion de missions',
        duties: 'Suit les temps, les coûts et la marge de chaque mission.',
      },
    ],
  },
  {
    id: 'finance',
    name: 'Finance',
    description:
      'Des opérations financières au reporting, avec la comptabilité, les fonds et la gestion du patrimoine.',
    icon: 'M3 21h18M5 18v-5m5 5V9m5 9v-7m4 7V5M5 8l5-4 5 2 4-3',
    occupations: [
      {
        name: 'Comptable',
        duties: 'Enregistre les opérations, rapproche les écritures et prépare la clôture.',
      },
      {
        name: 'Analyste financier',
        duties: 'Analyse les écarts, les risques et la performance des investissements.',
      },
      {
        name: 'Gestionnaire back-office',
        duties: 'Suit les opérations, leurs confirmations et les suspens.',
      },
      {
        name: 'Administrateur de fonds',
        duties:
          'Suit la valorisation, les mouvements de capitaux et les rapports aux investisseurs.',
      },
      {
        name: 'Conseiller en gestion de patrimoine',
        duties: 'Analyse les besoins du client et prépare les revues de portefeuille.',
      },
    ],
  },
  {
    id: 'btp',
    name: 'BTP et construction',
    description:
      'De l’estimation des travaux à la réception du chantier, avec le suivi des équipes, des coûts et des sous-traitants.',
    icon: 'M3 19h18v2H3zm2 0v-3a7 7 0 0 1 4-6.3M19 19v-3a7 7 0 0 0-4-6.3M9 14V8h6v6',
    occupations: [
      {
        name: 'Conducteur de travaux',
        duties:
          'Coordonne les entreprises intervenantes et suit le planning, le budget et la réception des travaux.',
      },
      {
        name: 'Chef de chantier',
        duties:
          'Répartit les tâches sur le terrain, organise les livraisons et vérifie l’avancement et la sécurité.',
      },
      {
        name: 'Métreur',
        duties:
          'Calcule les quantités à partir des plans et établit les estimations pour les devis.',
      },
      {
        name: 'Technicien de bureau d’études',
        duties:
          'Prépare les plans d’exécution et vérifie leur cohérence avec les contraintes du chantier.',
      },
      {
        name: 'Gestionnaire de sous-traitance',
        duties:
          'Suit les contrats, les justificatifs et les situations de travaux avant leur paiement.',
      },
    ],
  },
  {
    id: 'industrie-manufacturiere',
    name: 'Industrie manufacturière',
    description:
      'De la préparation des ordres de fabrication au contrôle des produits finis, avec le suivi des équipements et des procédés.',
    icon: 'M3 21V10l6 3.5V10l6 3.5V5h4l2 16H3Zm4-4h2m3 0h2m3 0h1',
    occupations: [
      {
        name: 'Responsable de production',
        duties:
          'Organise les ateliers et suit les volumes, les délais et les moyens de fabrication.',
      },
      {
        name: 'Technicien de maintenance industrielle',
        duties:
          'Planifie les interventions préventives, diagnostique les pannes et remet les équipements en service.',
      },
      {
        name: 'Responsable qualité industrielle',
        duties:
          'Suit les contrôles de fabrication, analyse les non-conformités et pilote les actions correctives.',
      },
      {
        name: 'Technicien méthodes',
        duties:
          'Définit les gammes de fabrication, les temps de référence et les besoins en outillage.',
      },
      {
        name: 'Ordonnanceur de production',
        duties:
          'Séquence les ordres de fabrication selon les capacités, les matières disponibles et les dates de livraison.',
      },
    ],
  },
  {
    id: 'commerce',
    name: 'Commerce et e-commerce',
    description:
      'De la gestion de l’offre au service après-vente, pour les ventes en magasin et en ligne.',
    icon: 'M3 10h18l-2-5H5l-2 5Zm0 0v1a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0v-1M5 14v6h14v-6m-9 6v-4h4v4',
    occupations: [
      {
        name: 'Gestionnaire de gamme',
        duties: 'Pilote l’assortiment, les prix et les promotions selon les ventes et les marges.',
      },
      {
        name: 'Gestionnaire de catalogue produit',
        duties:
          'Tient à jour les références, les attributs et les fiches produits sur les différents canaux de vente.',
      },
      {
        name: 'Gestionnaire de commandes',
        duties:
          'Suit les commandes, les disponibilités et les expéditions, puis traite les écarts de livraison.',
      },
      {
        name: 'Responsable de point de vente',
        duties:
          'Coordonne l’équipe, l’implantation des produits et les opérations quotidiennes du magasin.',
      },
      {
        name: 'Responsable du service après-vente',
        duties: 'Organise le traitement des réclamations, des retours et des remboursements.',
      },
    ],
  },
];

export const sharedFunctions = [
  'Facturation',
  'Ressources humaines',
  'Systèmes d’information',
  'Juridique',
  'Achats indirects',
] as const;
