import { AlertTriangle } from 'lucide-react'

export default function DemoBanner() {
  return (
    <div className="demo-banner flex items-center px-4">
      <div className="flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 flex-shrink-0" />
        <span>
          <strong>SYNTHETIC DEMO MODE</strong> — Simulated data only. Not for clinical use. No real patient data or dispatch.
        </span>
      </div>
    </div>
  )
}
