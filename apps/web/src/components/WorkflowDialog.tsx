import { useEffect, useRef, type ReactNode } from 'react'

export default function WorkflowDialog({ title, onClose, children }: {
  title: string
  onClose: () => void
  children: ReactNode
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current
    element?.showModal()
    return () => element?.close()
  }, [])

  return (
    <dialog
      ref={dialog}
      aria-labelledby="workflow-dialog-title"
      onCancel={(event) => { event.preventDefault(); onClose() }}
      className="w-[calc(100%-2rem)] max-w-xl rounded-xl bg-white p-0 shadow-xl backdrop:bg-black/50"
    >
      <div className="flex items-center justify-between gap-4 border-b border-gray-200 px-4 py-3">
        <h2 id="workflow-dialog-title" className="text-lg font-semibold text-gray-900">{title}</h2>
        <button type="button" className="btn-ghost btn-sm" onClick={onClose} aria-label="Close dialog">Close</button>
      </div>
      <div className="space-y-4 p-4">{children}</div>
    </dialog>
  )
}
