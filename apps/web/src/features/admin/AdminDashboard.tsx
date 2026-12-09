import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'

export default function AdminDashboard() {
  const [scenarioId, setScenarioId] = useState('baseline')
  const evidence = useQuery({ queryKey: ['demo-evidence'], queryFn: () => api.getDemoEvidence() })
  const scenario = evidence.data?.scenarios.find((entry) => entry.id === scenarioId)

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Admin Dashboard</h1>
          <p className="text-sm text-gray-600">Synthetic demo scenarios and operational evidence</p>
        </div>
        <button className="btn-secondary btn-sm" onClick={() => evidence.refetch()}>Refresh Evidence</button>
      </header>
      {evidence.isLoading && <p>Loading demo evidence…</p>}
      {evidence.isError && <p role="alert" className="text-danger-700">Could not load authorized demo evidence.</p>}
      {evidence.data && (
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <section aria-label="Scenario selection" className="card space-y-3 p-4">
            <h2 className="font-semibold">Demo Scenarios</h2>
            <p className="text-sm">{evidence.data.facility_count} synthetic facilities seeded.</p>
            <label className="label" htmlFor="demo-scenario">Choose a demo walkthrough</label>
            <select id="demo-scenario" className="input" value={scenarioId} onChange={(event) => setScenarioId(event.target.value)}>
              {evidence.data.scenarios.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
            </select>
            {scenario && <p className="text-sm text-gray-600">{scenario.description}</p>}
          </section>
          <section aria-label="Audit evidence" className="card space-y-3 p-4">
            <h2 className="font-semibold">Audit Evidence</h2>
            <p>{evidence.data.audit_count} persisted audit records</p>
            {evidence.data.event_counts.length > 0 ? (
              <dl className="space-y-1 text-sm">
                {evidence.data.event_counts.map(({ event_type, count }) => (
                  <div key={event_type} className="flex justify-between border-t border-gray-100 py-1">
                    <dt>{event_type}</dt><dd>{count}</dd>
                  </div>
                ))}
              </dl>
            ) : <p className="text-sm text-gray-600">No persisted incident events.</p>}
          </section>
        </div>
      )}
    </div>
  )
}
