import { SparkIcon } from './icons'

const SUGGESTIONS = [
  {
    title: 'Leg WebSockets uit',
    prompt:
      'Leg in het kort uit hoe WebSockets werken en wanneer je ze gebruikt in plaats van gewone HTTP-requests.',
  },
  {
    title: 'Codeerhulp',
    prompt:
      'Schrijf een Python-functie die een lijst ontdubbelt met behoud van volgorde, met een korte uitleg.',
  },
  {
    title: 'Brainstorm',
    prompt:
      'Bedenk vijf originele namen voor een koffiebar in Utrecht, met per naam een korte onderbouwing.',
  },
  {
    title: 'Fout opsporen',
    prompt: 'Mijn Node-server crasht met "EADDRINUSE". Wat betekent die fout en hoe los ik hem op?',
  },
]

export function EmptyState({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <div className="empty">
      <span className="empty__mark" aria-hidden="true">
        <SparkIcon size={22} />
      </span>
      <h1 className="empty__title">Waar wil je aan werken?</h1>
      <p className="empty__subtitle">
        Stel een vraag, plak code of begin met een van de voorbeelden hieronder.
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
