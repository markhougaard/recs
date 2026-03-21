import { useState } from 'react'

const inputStyle = 'w-full bg-neutral-800 border border-neutral-700 rounded px-3 py-2 text-stone-200 placeholder:text-stone-500 focus:outline-none focus:border-amber-700 min-h-[44px]'
const btnBase = 'py-3 px-4 rounded font-medium text-base transition-colors min-h-[44px]'

const CATEGORIES = [
  'Restaurants', 'Hotels', 'Cafes', 'Shops', 'Bakeries',
  'Attractions', 'Brands', 'Wines', 'Watches', 'Bikes', 'Cities',
]

function DuplicateBadge({ status, existingFile }) {
  if (!status) return null
  if (status === 'new') {
    return <span className="text-xs px-2 py-0.5 rounded bg-green-900/50 text-green-400 border border-green-800">new</span>
  }
  if (status === 'in_vault') {
    return (
      <span className="text-xs px-2 py-0.5 rounded bg-amber-900/50 text-amber-400 border border-amber-800" title={existingFile}>
        in vault
      </span>
    )
  }
  if (status === 'similar') {
    return (
      <span className="text-xs px-2 py-0.5 rounded bg-yellow-900/50 text-yellow-400 border border-yellow-800" title={`Similar to: ${existingFile}`}>
        similar
      </span>
    )
  }
  return null
}

export default function PreviewPanel({ data, onChange, onCommitted, onBack, duplicateInfo }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  function updateSource(field, value) {
    onChange({ ...data, source: { ...data.source, [field]: value } })
  }

  function updatePlace(index, field, value) {
    const places = [...data.places]
    places[index] = { ...places[index], [field]: value }
    onChange({ ...data, places })
  }

  function removePlace(index) {
    onChange({ ...data, places: data.places.filter((_, i) => i !== index) })
  }

  function addPlace() {
    onChange({
      ...data,
      places: [...data.places, { name: '', handle: '', description: '', neighborhood: '' }],
    })
  }

  function updateField(field, value) {
    onChange({ ...data, [field]: value })
  }

  async function handleCommit() {
    setLoading(true)
    setError('')
    try {
      const resp = await fetch('/api/commit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
      })
      const result = await resp.json()
      if (!resp.ok) throw new Error(result.detail || 'Commit failed')
      onCommitted(result)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  function getDuplicateStatus(placeName) {
    if (!duplicateInfo?.places) return null
    return duplicateInfo.places.find(p => p.name === placeName)
  }

  const newPlaces = data.places.filter(p => p.name)
  const overviewDup = duplicateInfo?.overview

  return (
    <div className="space-y-4">
      {/* Source info */}
      <div className="bg-neutral-800/50 border border-neutral-700 rounded p-4 space-y-3">
        <h2 className="text-sm text-stone-500 uppercase tracking-wider">Source</h2>
        <div className="space-y-1">
          <input
            value={data.source.title}
            onChange={e => updateSource('title', e.target.value)}
            placeholder="Title"
            className={inputStyle}
          />
          {overviewDup && overviewDup.status !== 'new' && (
            <p className="text-xs text-amber-400">
              Title matches existing file: {overviewDup.existing_file}
            </p>
          )}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <input
            value={data.source.account}
            onChange={e => updateSource('account', e.target.value)}
            placeholder="Account"
            className={inputStyle}
          />
          <input
            value={data.location}
            onChange={e => updateField('location', e.target.value)}
            placeholder="City"
            className={inputStyle}
          />
        </div>
        <input
          value={data.tags?.join(', ') || ''}
          onChange={e => updateField('tags', e.target.value.split(',').map(t => t.trim()).filter(Boolean))}
          placeholder="Tags (comma separated)"
          className={inputStyle}
        />
        <select
          value={data.category || 'Restaurants'}
          onChange={e => updateField('category', e.target.value)}
          className={inputStyle}
        >
          {CATEGORIES.map(cat => (
            <option key={cat} value={cat}>{cat}</option>
          ))}
        </select>
      </div>

      {/* Places */}
      <div className="space-y-2">
        <h2 className="text-sm text-stone-500 uppercase tracking-wider">
          Places ({data.places.length})
        </h2>

        {data.places.map((place, i) => {
          const dupStatus = getDuplicateStatus(place.name)
          return (
            <div
              key={i}
              className="bg-neutral-800/50 border border-neutral-700 rounded p-3 space-y-2"
            >
              <div className="flex gap-2 items-start">
                <div className="flex-1 space-y-2">
                  <div className="flex items-center gap-2">
                    <input
                      value={place.name}
                      onChange={e => updatePlace(i, 'name', e.target.value)}
                      placeholder="Place name"
                      className={`${inputStyle} flex-1`}
                    />
                    <DuplicateBadge status={dupStatus?.status} existingFile={dupStatus?.existing_file} />
                  </div>
                  {dupStatus?.status === 'similar' && (
                    <p className="text-xs text-yellow-400 -mt-1">
                      Similar to: {dupStatus.existing_file}
                    </p>
                  )}
                  <div className="flex gap-2">
                    <div className="relative flex-1">
                      <span className="absolute left-3 top-1/2 -translate-y-1/2 text-stone-500">@</span>
                      <input
                        value={place.handle}
                        onChange={e => updatePlace(i, 'handle', e.target.value)}
                        placeholder="handle"
                        className={`${inputStyle} pl-7`}
                      />
                    </div>
                  </div>
                  <input
                    value={place.description}
                    onChange={e => updatePlace(i, 'description', e.target.value)}
                    placeholder="Description"
                    className={inputStyle}
                  />
                </div>
                <button
                  onClick={() => removePlace(i)}
                  className="text-stone-600 hover:text-red-400 text-xl px-1 min-h-[44px] min-w-[44px] flex items-center justify-center transition-colors"
                  title="Remove"
                >
                  x
                </button>
              </div>
            </div>
          )
        })}

        <button
          onClick={addPlace}
          className="w-full py-2 border border-dashed border-neutral-600 rounded text-stone-500 hover:text-stone-300 hover:border-neutral-500 transition-colors min-h-[44px]"
        >
          + Add place
        </button>
      </div>

      {/* Summary */}
      <div className="text-sm text-stone-500 text-center space-y-1">
        <p>
          Will create 1 overview + {newPlaces.length} place note{newPlaces.length !== 1 ? 's' : ''}
          {' '}({data.category || 'Restaurants'})
        </p>
        {duplicateInfo?.places && (() => {
          const counts = { new: 0, in_vault: 0, similar: 0 }
          duplicateInfo.places.forEach(p => { if (counts[p.status] !== undefined) counts[p.status]++ })
          const parts = []
          if (counts.new) parts.push(`${counts.new} new`)
          if (counts.in_vault) parts.push(`${counts.in_vault} in vault`)
          if (counts.similar) parts.push(`${counts.similar} similar`)
          return parts.length > 0 ? <p>{parts.join(', ')}</p> : null
        })()}
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={onBack}
          className={`${btnBase} flex-1 border border-neutral-600 text-stone-400 hover:text-stone-200 hover:border-neutral-500`}
        >
          Back
        </button>
        <button
          onClick={handleCommit}
          disabled={loading || newPlaces.length === 0}
          className={`${btnBase} flex-2 bg-amber-700 hover:bg-amber-600 text-white disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {loading ? 'Committing...' : 'Commit to vault'}
        </button>
      </div>

      {loading && (
        <div className="flex justify-center">
          <div className="w-6 h-6 border-2 border-amber-700 border-t-transparent rounded-full animate-spin" />
        </div>
      )}
    </div>
  )
}
