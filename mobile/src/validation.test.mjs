import assert from "node:assert/strict";
import test from "node:test";

import { dollarsToCents, validateDeposit, validateTransfer } from "./validation.mjs";

test("parses dollar input into cents", () => {
  assert.equal(dollarsToCents("25"), 2500);
  assert.equal(dollarsToCents("$1,250.50"), 125050);
  assert.equal(dollarsToCents("12.3"), 1230);
  assert.equal(dollarsToCents("12.345"), null);
  assert.equal(dollarsToCents("-1"), null);
});

test("rejects invalid transfers", () => {
  assert.equal(validateTransfer({ fromAccountId: "a", toAccountId: "a", amountCents: 100, maxCents: 250000 }), "Choose two different accounts.");
  assert.equal(validateTransfer({ fromAccountId: "a", toAccountId: "b", amountCents: 0, maxCents: 250000 }), "Enter an amount greater than zero.");
  assert.equal(validateTransfer({ fromAccountId: "a", toAccountId: "b", amountCents: 250001, maxCents: 250000 }), "Amount exceeds the $2,500 transfer limit.");
  assert.equal(validateTransfer({ fromAccountId: "a", toAccountId: "b", amountCents: 2500, maxCents: 250000 }), null);
});

test("rejects invalid deposits", () => {
  assert.match(validateDeposit({ accountId: "", amountCents: 100 }) || "", /account/i);
  assert.equal(validateDeposit({ accountId: "a", amountCents: 1500 }), null);
});
