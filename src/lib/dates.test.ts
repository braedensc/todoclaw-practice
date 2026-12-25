import { describe, expect, it, vi } from 'vitest'
import { dueInstant, formatDayHeading, formatDueTime, formatTimeInTZ, localDateInTZ } from './dates'

describe('localDateInTZ', () => {
  it('returns the calendar date for the instant in the given timezone', () => {
    // 03:30 UTC is still the 22nd in New York (UTC-4 in June) but the 23rd in Tokyo (UTC+9).
    const instant = new Date('2026-06-23T03:30:00Z')
    expect(localDateInTZ('America/New_York', instant)).toBe('2026-06-22')
    expect(localDateInTZ('Asia/Tokyo', instant)).toBe('2026-06-23')
    expect(localDateInTZ('UTC', instant)).toBe('2026-06-23')
  })

  it('zero-pads month and day to a stable YYYY-MM-DD', () => {
    expect(localDateInTZ('UTC', new Date('2026-01-05T12:00:00Z'))).toBe('2026-01-05')
  })

  it('is correct across a US spring-forward DST transition', () => {
    // 06:30 UTC on 2026-03-08 is 01:30 local (still EST, pre-jump) — same calendar day.
    expect(localDateInTZ('America/New_York', new Date('2026-03-08T06:30:00Z'))).toBe('2026-03-08')
  })

  it('throws RangeError on an unrecognized timezone', () => {
    expect(() => localDateInTZ('Not/AZone', new Date('2026-06-23T00:00:00Z'))).toThrow(RangeError)
  })
})

describe('dueInstant', () => {
  it('projects a wall-clock date + time in the zone to the instant it names', () => {
    // 10:30 in New York is UTC-4 in July (EDT) and UTC-5 in January (EST).
    expect(dueInstant('2026-07-22', '10:30', 'America/New_York').toISOString()).toBe(
      '2026-07-22T14:30:00.000Z',
    )
    expect(dueInstant('2026-01-22', '10:30', 'America/New_York').toISOString()).toBe(
      '2026-01-22T15:30:00.000Z',
    )
    // East of UTC.
    expect(dueInstant('2026-07-22', '10:30', 'Asia/Tokyo').toISOString()).toBe(
      '2026-07-22T01:30:00.000Z',
    )
    expect(dueInstant('2026-07-22', '10:30', 'UTC').toISOString()).toBe('2026-07-22T10:30:00.000Z')
  })

  it("accepts the Postgres `time` wire format 'HH:MM:SS'", () => {
    expect(dueInstant('2026-07-22', '10:30:00', 'America/New_York').toISOString()).toBe(
      '2026-07-22T14:30:00.000Z',
    )
  })

  it('resolves a nonexistent spring-forward time deterministically', () => {
    // 02:30 on 2026-03-08 does not exist in New York (clocks jump 02:00 EST → 03:00 EDT).
    // The two-pass correction settles one hour before the requested wall time (01:30 EST).
    expect(dueInstant('2026-03-08', '02:30', 'America/New_York').toISOString()).toBe(
      '2026-03-08T06:30:00.000Z',
    )
  })

  it('resolves an ambiguous fall-back time to its first occurrence', () => {
    // 01:30 on 2026-11-01 happens twice in New York (EDT, then again EST). First = EDT (-4).
    expect(dueInstant('2026-11-01', '01:30', 'America/New_York').toISOString()).toBe(
      '2026-11-01T05:30:00.000Z',
    )
  })

  it('throws RangeError on unparseable inputs', () => {
    expect(() => dueInstant('not-a-date', '10:30', 'UTC')).toThrow(RangeError)
    expect(() => dueInstant('2026-07-22', 'later', 'UTC')).toThrow(RangeError)
  })
})

describe('formatDueTime', () => {
  it("formats 'HH:MM' and the Postgres wire 'HH:MM:SS' identically (host locale)", () => {
    // Locale-proof: assert against the same Intl formatter the function must reduce to,
    // so the test pins behavior (a plain wall-clock reading) without pinning a locale.
    const expected = new Date(2000, 0, 1, 15, 0).toLocaleTimeString(undefined, {
      hour: 'numeric',
      minute: '2-digit',
    })
    expect(formatDueTime('15:00')).toBe(expected)
    expect(formatDueTime('15:00:00')).toBe(expected)
    expect(formatDueTime('15:00')).not.toBe('')
  })

  it('returns empty string for unparseable input', () => {
    expect(formatDueTime('later')).toBe('')
    expect(formatDueTime('')).toBe('')
  })
})

describe('formatDayHeading', () => {
  it('names today and yesterday, also across a month, a year and a clock change', () => {
    expect(formatDayHeading('2026-06-23', '2026-06-23')).toBe('Today')
    expect(formatDayHeading('2026-06-30', '2026-07-01')).toBe('Yesterday')
    expect(formatDayHeading('2025-12-31', '2026-01-01')).toBe('Yesterday')
    expect(formatDayHeading('2026-03-08', '2026-03-09')).toBe('Yesterday')
  })

  it('writes any other day as weekday and date, with the year only for another year', () => {
    expect(formatDayHeading('2026-12-20', '2026-12-25')).toBe('Sun, Dec 20')
    expect(formatDayHeading('2025-12-31', '2026-06-23')).toBe('Wed, Dec 31, 2025')
    expect(formatDayHeading('2026-01-02', '2026-06-23')).toBe('Fri, Jan 2')
  })

  it('keeps the calendar day on a device 14 hours ahead of UTC', () => {
    vi.stubEnv('TZ', 'Pacific/Kiritimati')
    expect(formatDayHeading('2026-12-20', '2026-12-25')).toBe('Sun, Dec 20')
    vi.unstubAllEnvs()
  })
})

describe('formatTimeInTZ', () => {
  it('writes the time on the clock of the given zone', () => {
    expect(formatTimeInTZ('2026-06-23T20:18:00Z', 'America/New_York')).toBe('at 4:18 PM')
    expect(formatTimeInTZ('2026-06-23T20:18:00Z', 'Asia/Tokyo')).toBe('at 5:18 AM')
  })

  it('returns an empty string for an unparseable instant', () => {
    expect(formatTimeInTZ('nope', 'UTC')).toBe('')
  })
})
