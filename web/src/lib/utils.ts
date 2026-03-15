/**
 * Junta classes condicionalmente (estilo clsx/classnames).
 */
export function cn(...classes: (string | undefined | false | null)[]): string {
  return classes.filter(Boolean).join(" ");
}
