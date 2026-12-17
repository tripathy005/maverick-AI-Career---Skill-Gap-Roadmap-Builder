import assert from 'node:assert/strict'
import test from 'node:test'
import { validatePassword } from './src/utils/authValidation.js'
import { getPasswordChecks } from './src/utils/passwordValidation.js'

const valid = 'Q7!kZ8m#'

test('password creation accepts the minimum, longer passwords, and the maximum', () => {
  for (const length of [8, 9, 12, 15, 64, 128]) {
    assert.equal(validatePassword(valid.padEnd(length, 'x')), '')
  }
  assert.match(validatePassword(valid.padEnd(129, 'x')), /128 characters/)
})

test('the requirement indicator and submit validation enforce each composition rule', () => {
  for (const [key, password] of [
    ['length', 'Q7!kZ8m'],
    ['uppercase', 'q7!kz8m#'],
    ['lowercase', 'Q7!KZ8M#'],
    ['number', 'Qx!kZym#'],
    ['special', 'Q7akZ8mB'],
    ['special', 'Q7akZ8m '],
  ]) {
    assert.equal(getPasswordChecks(password)[key], false)
    assert.notEqual(validatePassword(password), '')
  }
})

test('password length uses Unicode code points and the composition rules accept Unicode', () => {
  const unicode = '\u00c9\u00f1\u0662q\u{1f9ed}xyz'
  assert.equal(validatePassword(unicode), '')
  assert.notEqual(validatePassword(unicode.slice(0, -1)), '')
  assert.equal(validatePassword(valid + '\u{1f9ed}'.repeat(120)), '')
  assert.notEqual(validatePassword(valid + '\u{1f9ed}'.repeat(121)), '')
  assert.notEqual(validatePassword(valid + '\0'), '')
  assert.notEqual(validatePassword(valid + '\ud800'), '')
})
