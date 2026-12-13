import { WorkspaceModule } from './workspace-sectors';

type RegisterModule = Exclude<WorkspaceModule, 'factures' | 'connaissances'>;

const circle = (x: number, y: number, r: number) =>
  `M${x + r} ${y}a${r} ${r} 0 1 1-${2 * r} 0 ${r} ${r} 0 0 1 ${2 * r} 0Z`;

/**
 * Tracé SVG (grille 16 × 16, trait seul) de chaque activité de la barre latérale.
 * Le type exige une icône par module : une nouvelle activité ne compile pas sans la sienne.
 */
export const NAVIGATION_ICONS: Readonly<Record<RegisterModule, string>> = {
  // Fonctions transverses
  facturation:
    'M3 1.5h10v13l-2-1.25-1.5 1.25L8 13.25 6.5 14.5 5 13.25 3 14.5zM10 5.25a2.5 2.5 0 1 0 0 4.5M5.5 6.75h3.5M5.5 8.25h3.5',
  'ressources-humaines': `${circle(6, 4.75, 2.25)}M1.5 13.5c0-2.5 2-4 4.5-4s4.5 1.5 4.5 4M11 2.75a2 2 0 0 1 0 4M12.5 9.75c1.25.5 2 1.75 2 3.5`,
  'systemes-information': 'M1.5 2.5h13v8.5h-13zM6 14h4M8 11v3',
  juridique:
    'M8 2v11.5M4.5 14h7M3 4.5h10M3 4.5 1.5 8.5a1.5 1.5 0 0 0 3 0zM13 4.5l-1.5 4a1.5 1.5 0 0 0 3 0z',
  'achats-indirects': `M1 2h2l1.75 8h8L14.5 4.5H4${circle(6, 13, 1.25)}${circle(12, 13, 1.25)}`,
  // Assurance
  sinistres: 'M8 1.75 14.75 13.5H1.25zM8 6v3.5M8 11.5v.01',
  devis:
    'M3 1.5h10v13H3zM5 4h6v2.5H5zM5.5 9h.01M8 9h.01M10.5 9h.01M5.5 11.5h.01M8 11.5h.01M10.5 11.5h.01',
  polices: 'M8 1.5 13.5 3.5v4.25c0 3.25-2.5 5.75-5.5 6.75-3-1-5.5-3.5-5.5-6.75V3.5z',
  attestations: `M2 2.5h12v8.5H9.5M6.5 11H2zM4.5 5h7M4.5 7.5h3${circle(11, 8.75, 1.5)}M10 10.25 9.5 14l1.5-.75 1.5.75-.5-3.75`,
  soumissions: 'M1.5 9 3.5 2.5h9L14.5 9v4.5h-13zM1.5 9h4l1 1.5h3l1-1.5h4',
  // Chaîne d'approvisionnement
  approvisionnements: 'M4 2.5H2.5v12h11v-12H12M5.5 1.5h5v2h-5zM5 7h6M5 9.5h6M5 12h3.5',
  stocks: 'M2 8.5h5.5V14H2zm6.5 0H14V14H8.5zM5.25 3h5.5v5.5h-5.5z',
  livraisons: `M1 3.5h8.5v8H1zM9.5 6h3L15 8.75v2.75h-5.5${circle(4, 12.5, 1.25)}${circle(12, 12.5, 1.25)}`,
  douane: `${circle(8, 8, 6.5)}M1.5 8h13M8 1.5C6 3.5 5.25 5.5 5.25 8S6 12.5 8 14.5M8 1.5c2 2 2.75 4 2.75 6.5S10 12.5 8 14.5`,
  fournisseurs: 'M1.5 14.5V7l4 2.5V7l4 2.5V3h4v11.5zM4 12h1.5m2 0H9m2 0h1.5',
  // Agences et services
  'missions-clients': `${circle(8, 8, 6.5)}${circle(8, 8, 3)}M8 8h.01`,
  'demandes-clients': 'M2 2.5h12V11H6.5l-3 3v-3H2zM5 6h6M5 8h4',
  'integration-clients': `${circle(6.5, 4.5, 2.5)}M1.5 14c0-2.75 2.25-4.5 5-4.5 1 0 2 .25 2.75.75M12.5 9.5v5M10 12h5`,
  'rapports-clients': 'M2 14.5h12M3.5 12V8.5M6.5 12V4M9.5 12V6.5M12.5 12V2.5',
  // Finance
  'clotures-financieres': 'M2 3h12v11.5H2zM2 6.5h12M5 1.5v3M11 1.5v3M5.75 10.25l1.5 1.5 3-3',
  rapprochements: 'M2 5h11m-2.5-2.5L13 5l-2.5 2.5M14 11H3m2.5-2.5L3 11l2.5 2.5',
  patrimoine: 'M1.5 5.5 8 2l6.5 3.5zM3 7v5.5M6.25 7v5.5M9.75 7v5.5M13 7v5.5M1.5 14.5h13',
  conformite: 'M4 2.5H2.5v12h11v-12H12M5.5 1.5h5v2h-5zM5.5 9l1.75 1.75L10.5 7.5',
  fonds: 'M7 2.5A6 6 0 1 0 13.5 9H7zM9 1.5A5.5 5.5 0 0 1 14.5 7H9z',
  // BTP et construction
  chantiers: 'M1.5 12h13v1.5h-13zM2.5 12c0-3.5 2.5-6 5.5-6s5.5 2.5 5.5 6M6.5 6.25V3.5h3v2.75',
  'situations-travaux': 'M1.5 1.5v13h13M4 11l3-3.5 2.5 2L14 4M11 4h3v3',
  'sous-traitants': `${circle(8, 3.25, 1.75)}${circle(3, 12.75, 1.75)}${circle(13, 12.75, 1.75)}M8 5v3.5M4.25 11.5 8 8.5l3.75 3`,
  // Industrie manufacturière
  'ordres-fabrication': `${circle(8, 8, 2.25)}M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4`,
  'non-conformites': `${circle(8, 8, 6.5)}M5.75 5.75l4.5 4.5m0-4.5-4.5 4.5`,
  maintenance:
    'M10.5 1.75a3.5 3.5 0 0 0-3.25 4.75L1.75 12A1.6 1.6 0 0 0 4 14.25l5.5-5.5a3.5 3.5 0 0 0 4.75-3.25l-2 2-2-.5-.5-2z',
  // Commerce
  'commandes-clients': 'M2.5 5h11l-1 9.5h-9zM5.5 7V4a2.5 2.5 0 0 1 5 0v3',
  retours: 'M5.5 3 2 6.5 5.5 10M2 6.5h8a4 4 0 0 1 0 8H7',
  reassorts: 'M13.5 2.5V6H10M2.5 13.5V10H6M3.25 6A5 5 0 0 1 13 6M12.75 10A5 5 0 0 1 3 10',
};

/** Icône générique d'une activité inconnue du client (catalogue plus récent que l'interface). */
const FALLBACK_ICON = 'M2 5h12v8.5H2zm4 0V2.5h4V5m-8 3.5h12m-7 0v1h2v-1';

export function navigationIcon(module: string): string {
  return NAVIGATION_ICONS[module as RegisterModule] ?? FALLBACK_ICON;
}
