const SUGGESTIONS = [
  {
    title: 'Explain WebSockets',
    prompt:
      'Briefly explain how WebSockets work and when to use them instead of ordinary HTTP requests.',
  },
  {
    title: 'Coding help',
    prompt:
      'Write a Python function that removes duplicates from a list while keeping the order, with a short explanation.',
  },
  {
    title: 'Brainstorm',
    prompt:
      'Come up with five original names for a coffee bar in Utrecht, with a short reason for each one.',
  },
  {
    title: 'Debug an error',
    prompt:
      'My Node server crashes with "EADDRINUSE". What does that error mean and how do I fix it?',
  },
]

export function EmptyState({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <div className="empty">
      <h1 className="empty__title">What would you like to work on?</h1>
      <p className="empty__subtitle">
        Ask a question, paste some code or start with one of the examples below.
      </p>

      <div className="suggestions">
        {SUGGESTIONS.map((suggestion) => (
          <button
            key={suggestion.title}
            type="button"
            className="suggestion"
            onClick={() => onPick(suggestion.prompt)}
          >
            <span className="suggestion__title">{suggestion.title}</span>
            <span className="suggestion__text">{suggestion.prompt}</span>
          </button>
        ))}
      </div>
    </div>
  )
}
