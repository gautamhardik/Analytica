const CENTS = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const INTEGER = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const DECIMAL = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });

export const money = (value: number) => `R$ ${CENTS.format(value)}`;

/** R$ 1.18M / R$ 43.2K / R$ 160.58, the same rule as the API. */
export function moneyShort(value: number): string {
  const size = Math.abs(value);
  if (size >= 1e6) return `R$ ${(value / 1e6).toFixed(2)}M`;
  if (size >= 1e4) return `R$ ${(value / 1e3).toFixed(1)}K`;
  return money(value);
}

/** Keeps "R$" and its number on one line inside running text. */
export const unbroken = (text: string) => text.replaceAll("R$ ", "R$\u00a0");

export const integer = (value: number) => INTEGER.format(value);
export const decimal = (value: number) => DECIMAL.format(value);
export const percent = (value: number, digits = 1) => `${value.toFixed(digits)}%`;

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2017-11" -> "Nov 2017" */
export function month(value: string): string {
  const [year, number] = value.split("-");
  return `${MONTHS[Number(number) - 1] ?? number} ${year}`;
}

/** "2018-08-21" -> "21 Aug 2018" */
export function day(value: string): string {
  const [year, number, date] = value.split("-");
  return `${Number(date)} ${MONTHS[Number(number) - 1]} ${year}`;
}

export const title = (value: string) =>
  value.replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
