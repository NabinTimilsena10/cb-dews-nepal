import { describe, expect, it } from 'vitest'

import { en } from './en'
import { ne } from './ne'

function keys(object: object, prefix = ''): string[] {
  return Object.entries(object).flatMap(([key, value]) =>
    typeof value === 'object' ? keys(value as object, `${prefix}${key}.`) : [`${prefix}${key}`],
  )
}

describe('translations', () => {
  it('Nepali has every English text and no empty ones', () => {
    expect(keys(ne).sort()).toEqual(keys(en).sort())
    expect(keys(ne).filter((key) => !key.split('.').reduce((o: never, k) => o[k], ne as never))).toEqual([])
  })

  it('the demo badge says DEMO – NOT REAL in both languages', () => {
    expect(en.demo.badge).toBe('DEMO – NOT REAL')
    expect(ne.demo.badge).toBe('डेमो – वास्तविक होइन')
  })
})
