export function validateTransfer(input: {
  fromAccountId: string;
  toAccountId: string;
  amountCents: number;
  maxCents: number;
}): string | null;

export function validateDeposit(input: { accountId: string; amountCents: number }): string | null;

export function dollarsToCents(value: string): number | null;
