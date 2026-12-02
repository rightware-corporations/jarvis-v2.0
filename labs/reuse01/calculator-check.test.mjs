import { test } from 'node:test';
import assert from 'node:assert/strict';
import { multiplicationFixtureCheck as check } from './calculator-check.mjs';

test('historical false positive is rejected', () => {
  const displayed = 'Quanto é 12 vezes 7?  12 × 7 = 84,0.  Cálculo: (12 × 7) / 12 × 100 = 84,0%.  O que foi feito: Multiplicação direta de 12 por 7.';
  assert.equal(/84/.test(displayed), true);
  assert.equal(check(displayed, 1).pass, false);
});
test('correct dimensionless result with tool activity', () => {
  for (const answer of ['12 × 7 = 84.', 'Resultado: 84,0.', '84.00']) assert.equal(check(answer, 1).pass, true);
});
test('reject substring, fraction and unrelated percentages', () => {
  for (const answer of ['184', '84,5', '84.01', '84 por cento', '84 percent', '84％']) assert.equal(check(answer, 1).pass, false);
});
test('no tool activity does not pass', () => {
  for (const calls of [0, null, undefined, '1', -1]) assert.equal(check('84', calls).pass, false);
});
