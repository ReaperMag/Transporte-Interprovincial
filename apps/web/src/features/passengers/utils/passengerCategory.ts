import type { PassengerCategory } from '../services/reservation.service';

/** Nombre legible de cada categoría de pasajero, en minúsculas para usarlo en una frase. */
export const PASSENGER_CATEGORY_LABELS: Record<PassengerCategory, string> = {
  regular: 'regular',
  minor: 'menor de edad',
  senior: 'tercera edad',
  disability: 'persona con discapacidad',
};

export function getPassengerCategoryLabel(category: string): string {
  return PASSENGER_CATEGORY_LABELS[category as PassengerCategory] ?? category;
}
