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

  function handleExtracted(data) {
    setExtraction(data)
    setState('preview')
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
