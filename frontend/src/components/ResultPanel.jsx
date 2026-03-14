const btnBase = 'w-full py-3 px-4 rounded font-medium text-base transition-colors min-h-[44px]'

export default function ResultPanel({ prUrl, filesCreated, filesSkipped, onReset }) {
  return (
    <div className="space-y-6 text-center">
      <div className="bg-neutral-800/50 border border-neutral-700 rounded p-6 space-y-4">
        <div className="text-green-400 text-3xl">done</div>

        <a
          href={prUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="block text-amber-400 hover:text-amber-300 underline underline-offset-4 break-all"
        >
          {prUrl}
        </a>

        <div className="text-left text-sm space-y-2 mt-4">
          <p className="text-stone-500">Created ({filesCreated.length}):</p>
          <ul className="text-stone-400 space-y-1">
            {filesCreated.map((f, i) => (
              <li key={i} className="font-mono text-xs">{f}</li>
            ))}
          </ul>

          {filesSkipped.length > 0 && (
            <>
              <p className="text-stone-500 mt-3">Skipped (already exist):</p>
              <ul className="text-stone-400 space-y-1">
                {filesSkipped.map((f, i) => (
                  <li key={i} className="font-mono text-xs">{f}</li>
                ))}
              </ul>
            </>
          )}
        </div>
      </div>

      <button
        onClick={onReset}
        className={`${btnBase} bg-amber-700 hover:bg-amber-600 text-white`}
      >
        New extraction
      </button>
    </div>
  )
}
