export function validateTransfer(input) {
  if (!input.fromAccountId || !input.toAccountId) return "Choose both accounts.";
  if (input.fromAccountId === input.toAccountId) return "Choose two different accounts.";
  if (!Number.isInteger(input.amountCents) || input.amountCents <= 0) return "Enter an amount greater than zero.";
  if (input.amountCents > input.maxCents) return "Amount exceeds the $2,500 transfer limit.";
  return null;
}

export function validateDeposit(input) {
  if (!input.accountId) return "Choose an account.";
  if (!Number.isInteger(input.amountCents) || input.amountCents <= 0) return "Enter a deposit amount greater than zero.";
  if (input.amountCents > 100_000_000) return "Amount is too large for this demo.";
  return null;
}

export function dollarsToCents(value) {
  const cleaned = value.trim().replace(/[$,]/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) return null;
  const [whole, fraction = ""] = cleaned.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}
