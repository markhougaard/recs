import { useState, useRef } from 'react'

const btnBase = 'w-full py-3 px-4 rounded font-medium text-base transition-colors min-h-[44px]'
const btnPrimary = `${btnBase} bg-amber-700 hover:bg-amber-600 text-white disabled:opacity-40 disabled:cursor-not-allowed`
const inputStyle = 'w-full bg-neutral-800 border border-neutral-700 rounded px-3 py-3 text-stone-200 placeholder:text-stone-500 focus:outline-none focus:border-amber-700 min-h-[44px]'

export default function InputPanel({ onExtracted }) {
  const [tab, setTab] = useState('screenshots')
  const [url, setUrl] = useState('')
  const [files, setFiles] = useState([])
  const [account, setAccount] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const fileInput = useRef(null)

  async function handleUrlExtract() {
    setLoading(true)
    setError('')
    try {
      const resp = await fetch('/api/extract/url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url }),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.detail || 'Extraction failed')
      onExtracted(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleImageExtract() {
    setLoading(true)
    setError('')
    try {
      const form = new FormData()
      files.forEach(f => form.append('images', f))
      if (account) form.append('account', account)
      const resp = await fetch('/api/extract/images', {
        method: 'POST',
        body: form,
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.detail || 'Extraction failed')
      onExtracted(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  function handleFiles(e) {
    const selected = Array.from(e.target.files || [])
    setFiles(prev => [...prev, ...selected].slice(0, 10))
  }

  function handleDrop(e) {
    e.preventDefault()
    const dropped = Array.from(e.dataTransfer.files).filter(f => f.type.startsWith('image/'))
    setFiles(prev => [...prev, ...dropped].slice(0, 10))
  }

  function removeFile(index) {
    setFiles(prev => prev.filter((_, i) => i !== index))
  }

  const tabBtn = (name, label) => (
    <button
      onClick={() => { setTab(name); setError('') }}
      className={`flex-1 py-2.5 text-sm font-medium rounded-t transition-colors min-h-[44px] ${
        tab === name
          ? 'bg-neutral-800 text-stone-200 border-b-2 border-amber-700'
          : 'text-stone-500 hover:text-stone-300'
      }`}
    >
      {label}
    </button>
  )

  return (
    <div>
      <div className="flex gap-1 mb-0">
        {tabBtn('screenshots', 'Screenshots')}
        {tabBtn('url', 'URL')}
      </div>

      <div className="bg-neutral-800/50 rounded-b border border-neutral-700 border-t-0 p-4">
        {tab === 'url' && (
          <div className="space-y-3">
            <p className="text-sm text-stone-500">
              Paste an Instagram post URL. May fail due to rate limits.
            </p>
            <input
              type="url"
              value={url}
              onChange={e => setUrl(e.target.value)}
              placeholder="https://instagram.com/p/..."
              className={inputStyle}
            />
            <button
              onClick={handleUrlExtract}
              disabled={!url || loading}
              className={btnPrimary}
            >
              {loading ? 'Extracting...' : 'Extract'}
            </button>
          </div>
        )}

        {tab === 'screenshots' && (
          <div className="space-y-3">
            <div
              onClick={() => fileInput.current?.click()}
              onDrop={handleDrop}
              onDragOver={e => e.preventDefault()}
              className="border-2 border-dashed border-neutral-600 rounded-lg p-6 text-center cursor-pointer hover:border-amber-700 transition-colors"
            >
              <p className="text-stone-400 text-sm">
                {files.length === 0
                  ? 'Tap or drop screenshots here (max 10)'
                  : `${files.length} image${files.length > 1 ? 's' : ''} selected`}
              </p>
              <input
                ref={fileInput}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                multiple
                onChange={handleFiles}
                className="hidden"
              />
            </div>

            {files.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {files.map((f, i) => (
                  <div key={i} className="relative group">
                    <img
                      src={URL.createObjectURL(f)}
                      alt={f.name}
                      className="w-16 h-16 object-cover rounded border border-neutral-700"
                    />
                    <button
                      onClick={() => removeFile(i)}
                      className="absolute -top-1.5 -right-1.5 w-5 h-5 bg-red-600 text-white rounded-full text-xs flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity"
                    >
                      x
                    </button>
                  </div>
                ))}
              </div>
            )}

            <input
              type="text"
              value={account}
              onChange={e => setAccount(e.target.value)}
              placeholder="Source account (optional)"
              className={inputStyle}
            />

            <button
              onClick={handleImageExtract}
              disabled={files.length === 0 || loading}
              className={btnPrimary}
            >
              {loading ? 'Extracting...' : 'Extract'}
            </button>
          </div>
        )}

        {error && (
          <p className="mt-3 text-red-400 text-sm">{error}</p>
        )}

        {loading && (
          <div className="mt-4 flex justify-center">
            <div className="w-6 h-6 border-2 border-amber-700 border-t-transparent rounded-full animate-spin" />
          </div>
        )}
      </div>
    </div>
  )
}
