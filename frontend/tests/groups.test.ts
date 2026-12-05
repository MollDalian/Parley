import assert from 'node:assert/strict'
import test from 'node:test'
import type { ConversationSummary } from '../src/lib/conversations.ts'
import { groupConversations } from '../src/lib/groups.ts'

const now = new Date(2026, 5, 15, 12, 0)

function conversation(id: string, daysAgo: number, pinned = false): ConversationSummary {
  const updated = new Date(2026, 5, 15 - daysAgo, 9, 0).toISOString()
  return { id, pinned, updated_at: updated } as ConversationSummary
}

test('conversations are grouped by date, pinned first', () => {
  const groups = groupConversations(
    [
      conversation('pin', 30, true),
      conversation('now', 0),
      conversation('week', 6),
      conversation('old', 7),
    ],
    now,
  )

  assert.deepEqual(
    groups.map((group) => [group.label, group.conversations.map((item) => item.id)]),
    [
      ['Vastgepind', ['pin']],
      ['Vandaag', ['now']],
      ['Afgelopen 7 dagen', ['week']],
      ['Ouder', ['old']],
    ],
  )
})

test('empty groups are left out', () => {
  assert.deepEqual(groupConversations([], now), [])
  assert.deepEqual(
    groupConversations([conversation('now', 0)], now).map((group) => group.label),
    ['Vandaag'],
  )
})
