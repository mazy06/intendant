const euros = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR' });

/** Montant en centimes, affiché en euros (fr-FR). */
export function formatCents(cents: number): string {
  return euros.format(cents / 100);
}

/** Écart signé en centimes : « +350,00 € », « −120,00 € » ou « 0,00 € ». */
export function formatDelta(cents: number): string {
  if (cents === 0) return formatCents(0);
  return `${cents > 0 ? '+' : '−'}${formatCents(Math.abs(cents))}`;
}
