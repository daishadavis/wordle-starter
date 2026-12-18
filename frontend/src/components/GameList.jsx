const STATUS_TEXT = { in_progress: 'In progress', won: 'Won', lost: 'Lost' }

function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export default function GameList({ games, currentId, onSelect, onDelete }) {
  if (games.length === 0) {
    return <p className="empty">No games yet. Start one above.</p>
  }
  return (
    <ul className="game-list">
      {games.map((g) => (
        <li key={g.id} className={g.id === currentId ? 'active' : ''}>
          <button type="button" className="game-item" onClick={() => onSelect(g.id)}>
            <span className="game-length">{g.word_length}</span>
            <span className="game-meta">
              <span className={`badge ${g.status}`}>{STATUS_TEXT[g.status]}</span>
              <span className="game-detail">
                {g.guess_count}/{g.max_guesses} guesses · {formatDate(g.created_at)}
              </span>
            </span>
          </button>
          <button
            type="button"
            className="delete"
            onClick={() => onDelete(g.id)}
            aria-label="Delete game"
            title="Delete game"
          >
            ×
          </button>
        </li>
      ))}
    </ul>
  )
}
