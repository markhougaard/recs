import { useState } from 'react'
import InputPanel from './components/InputPanel'
import PreviewPanel from './components/PreviewPanel'
import ResultPanel from './components/ResultPanel'
import './index.css'

export default function App() {
  const [state, setState] = useState('input')
  const [extraction, setExtraction] = useState(null)
  const [prUrl, setPrUrl] = useState('')
  const [filesCreated, setFilesCreated] = useState([])
  const [filesSkipped, setFilesSkipped] = useState([])
  const [duplicateInfo, setDuplicateInfo] = useState(null)

  function handleExtracted(data) {
    setExtraction(data)
    setDuplicateInfo(null)
    setState('preview')

    // Check duplicates in background
    const placeNames = data.places.map(p => p.name).filter(Boolean)
    if (placeNames.length > 0) {
      fetch('/api/check-duplicates', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          place_names: placeNames,
          overview_title: data.source.title,
        }),
      })
        .then(r => r.ok ? r.json() : null)
        .then(info => { if (info) setDuplicateInfo(info) })
        .catch(() => {})
    }
  }

  function handleCommitted(result) {
    setPrUrl(result.pr_url)
    setFilesCreated(result.files_created)
    setFilesSkipped(result.files_skipped)
    setState('result')
  }

  function handleReset() {
    setState('input')
    setExtraction(null)
    setPrUrl('')
    setFilesCreated([])
    setFilesSkipped([])
    setDuplicateInfo(null)
  }

  return (
    <div className="min-h-screen flex flex-col items-center px-4 py-8 sm:py-12">
      <h1 className="text-2xl mb-8 text-stone-500 tracking-tight">
        vault/recs
      </h1>

      <div className="w-full max-w-xl">
        {state === 'input' && (
          <InputPanel onExtracted={handleExtracted} />
        )}
        {state === 'preview' && extraction && (
          <PreviewPanel
            data={extraction}
            onChange={setExtraction}
            onCommitted={handleCommitted}
            onBack={() => setState('input')}
            duplicateInfo={duplicateInfo}
          />
        )}
        {state === 'result' && (
          <ResultPanel
            prUrl={prUrl}
            filesCreated={filesCreated}
            filesSkipped={filesSkipped}
            onReset={handleReset}
          />
        )}
      </div>
    </div>
  )
}
