import type { ConversationSummary } from './conversations'

export interface ConversationGroup {
  label: string
  conversations: ConversationSummary[]
}

/**
 * Splits the (already sorted) list into headed groups. Pinned wins over the date;
 * empty groups are left out.
 */
export function groupConversations(
  list: ConversationSummary[],
  now = new Date(),
): ConversationGroup[] {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime()
  const week = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 6).getTime()

  const groups: ConversationGroup[] = ['Vastgepind', 'Vandaag', 'Afgelopen 7 dagen', 'Ouder'].map(
    (label) => ({ label, conversations: [] }),
  )

  for (const conversation of list) {
    const time = Date.parse(conversation.updated_at)
    const index = conversation.pinned ? 0 : time >= today ? 1 : time >= week ? 2 : 3
    groups[index].conversations.push(conversation)
  }

  return groups.filter((group) => group.conversations.length > 0)
}
