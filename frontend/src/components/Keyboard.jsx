const ROWS = [
  ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
  ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l'],
  ['enter', 'z', 'x', 'c', 'v', 'b', 'n', 'm', 'backspace'],
]

const RANK = { absent: 1, present: 2, correct: 3 }

/** Best-known status for each letter across all guesses. */
function letterStatuses(guesses) {
  const map = {}
  for (const g of guesses) {
    for (const { letter, status } of g.feedback) {
      if (!map[letter] || RANK[status] > RANK[map[letter]]) map[letter] = status
    }
  }
  return map
}

export default function Keyboard({ guesses, onKey, disabled }) {
  const statuses = letterStatuses(guesses)
  return (
    <div className="keyboard" aria-label="Keyboard">
      {ROWS.map((row, i) => (
        <div className="keyboard-row" key={i}>
          {row.map((key) => {
            const wide = key === 'enter' || key === 'backspace'
            return (
              <button
                key={key}
                type="button"
                className={`key ${wide ? 'wide' : ''} ${statuses[key] ?? ''}`}
                onClick={(e) => {
                  e.currentTarget.blur() // so a later physical Enter doesn't re-click it
                  onKey(key)
                }}
                disabled={disabled}
                aria-label={key === 'backspace' ? 'Delete letter' : key}
              >
                {key === 'backspace' ? '⌫' : key}
              </button>
            )
          })}
        </div>
      ))}
    </div>
  )
}
