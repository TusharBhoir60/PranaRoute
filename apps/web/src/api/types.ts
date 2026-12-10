export type UUID = string

export type UserRole = 'CREW' | 'DISPATCH' | 'HOSPITAL' | 'ADMIN'

export type PublicDemoRole = 'CREW' | 'DISPATCH' | 'HOSPITAL'

export interface User {
  id: UUID
  login: string
  role: UserRole
  facility_id: UUID | null
  crew_id?: UUID | null
  crew_label?: string | null
  is_public_demo?: boolean
  workspace_id?: UUID | null
  workspace_code?: string | null
  workspace_expires_at?: string | null
  active: boolean
  created_at: string
}

export interface DemoFacilityOption {
  fixture_key: string
  display_name: string
}

export interface DemoOptionsResponse {
  enabled: boolean
  roles: PublicDemoRole[]
  facilities: DemoFacilityOption[]
  crews: string[]
  workspace_ttl_seconds: number
}

export interface DemoSessionRequest {
  role: PublicDemoRole
  workspace_code?: string | null
  facility_fixture_key?: string | null
  crew_label?: string | null
}

export interface LoginRequest {
  login: string
  password: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
  demo_mode: boolean
}

export type IncidentState = 'CREATED' | 'EN_ROUTE' | 'ARRIVED' | 'HANDED_OVER' | 'CANCELLED'

export interface Incident {
  id: UUID
  crew_id: UUID
  state: IncidentState
  destination_facility_id: UUID | null
  destination_revision: number
  state_version: number
  fmc_at: string | null
  location_ref: string
  simulated: boolean
  created_at: string
  arrived_at: string | null
  handed_over_at: string | null
  cancelled_at: string | null
  handover_accounting_status?: string | null
}

export interface ClinicalPayload {
  incident_id: UUID
  pathway_code: string
  acuity_code: string
  age_band: string | null
  vitals: Record<string, any> | null
  observed_at: string
  purge_at: string | null
}

export interface CrewSummary {
  id: UUID
  demo_label: string
}

export interface IncidentCreate {
  crew_id: UUID
  location_ref: string
  pathway_code?: string
  acuity_code?: string
  fmc_at?: string
}

export interface IncidentIntakeRequest {
  pathway_code: string
  acuity_code: string
  origin: string
  vitals?: Record<string, any>
  observed_at: string
  expected_state_version: number
}

export interface IncidentEnRouteRequest {
  expected_state_version: number
}

export interface IncidentDestinationRequest {
  facility_id: UUID
  rank_snapshot_id?: UUID
  expected_state_version: number
  expected_destination_revision: number
  offer_request_id?: UUID
}

export interface IncidentVitalsRequest {
  sample_id: string
  observation_time: string
  vitals: Record<string, any>
  expected_state_version: number
}

export interface IncidentArriveRequest {
  expected_state_version: number
  expected_destination_revision: number
}

export interface IncidentHandoverRequest {
  expected_state_version: number
  acknowledgement: boolean
}

export interface IncidentCancelRequest {
  expected_state_version: number
  reason: string
}

// Ranking
export type DataQuality = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNKNOWN'

export interface RankedFacility {
  facility_id: UUID
  facility_name: string
  travel_minutes: number
  travel_distance_meters: number
  route_geometry_ref: string | null
  route_source: string
  route_observed_at: string
  route_restriction_version?: string
  readiness_observed_at?: string | null
  readiness_source?: string | null
  data_quality: DataQuality
  p_arrival: number | null
  door_minutes: number
  success_minutes: number | null
  failure_minutes: number | null
  ett_minutes: number | null
  fallback_facility_id: UUID | null
  status: 'PRIMARY' | 'ALTERNATE' | 'EXCLUDED' | 'ELIGIBLE'
  exclusion_codes: string[]
  policy_version: string
  ruleset_version: string
}

export interface ExcludedFacility {
  facility_id: UUID
  facility_name: string
  exclusion_codes: string[]
}

export interface RankRequest {
  expected_state_version: number
  location_ref: string
  restriction_version?: string
}

export interface RankResponse {
  rank_snapshot_id: UUID
  incident_id: UUID
  destination_revision: number
  ranked: RankedFacility[]
  excluded: ExcludedFacility[]
  computed_at: string
  fallback?: string | null
}

export interface RankSnapshot {
  id: UUID
  incident_id: UUID
  destination_revision: number
  input_version_refs: Record<string, any>
  ruleset_version: string
  policy_version: string
  ranked: RankedFacility[]
  excluded: ExcludedFacility[]
  computed_at: string
}

// Requests
export type RequestState = 'PENDING' | 'ACCEPTED_HELD' | 'ACCEPTED_OFFER' | 'REJECTED' | 'TIMED_OUT' | 'CANCELLED' | 'CAPACITY_CONFLICT'
export type RequestKind = 'SELECTED' | 'ALTERNATE'

export interface Request {
  id: UUID
  incident_id: UUID
  facility_id: UUID
  destination_revision: number
  state: RequestState
  kind: RequestKind
  bundle: Record<string, number>
  expires_at: string
  offer_expires_at: string | null
  version: number
  reason_code: string | null
  created_at: string
  responded_at: string | null
  response_actor: string | null
}

export interface RequestCreate {
  facility_id: UUID
  expected_state_version: number
  expected_destination_revision: number
  rank_snapshot_id: UUID
}

export interface RequestAcceptRequest {
  expected_request_version: number
  expected_destination_revision: number
}

export interface RequestRejectRequest {
  expected_request_version: number
  expected_destination_revision: number
  reason: string
}

// Holds
export type HoldState = 'ACTIVE' | 'CONSUMED' | 'RELEASED' | 'EXPIRED' | 'REVOKED'

export interface Hold {
  id: UUID
  incident_id: UUID
  facility_id: UUID
  request_id: UUID
  state: HoldState
  expires_at: string
  version: number
  created_at: string
  ended_at: string | null
  at_risk: boolean
}

export interface HoldRenewRequest {
  expected_hold_version: number
  latest_eta_minutes: number
}

export interface HoldReleaseRequest {
  expected_hold_version: number
  reason: string
}

// Hospitals
export type StabilizationStatus = 'CAPABLE' | 'NOT_CAPABLE' | 'UNKNOWN'
export type ServiceExistsStatus = 'EXISTS' | 'NOT_EXISTS' | 'UNKNOWN'
export type StaffedStatus = 'STAFFED' | 'NOT_STAFFED' | 'UNKNOWN'
export type EquipmentStatus = 'AVAILABLE' | 'UNAVAILABLE' | 'UNKNOWN'
export type OperationalStatus = 'OPEN' | 'CLOSED' | 'DEGRADED' | 'UNKNOWN'

export interface CapabilitySummary {
  service_code: string
  exists_status: ServiceExistsStatus
  staffed_status: StaffedStatus
  equipment_status: EquipmentStatus
  operational_status: OperationalStatus
  observed_at: string
  source: string
  version: number
}

export interface ResourceCapacitySummary {
  resource_type: string
  staffed_free_count: number
  operational_status: OperationalStatus
  observed_at: string
  version: number
}

export interface ReadinessSummary {
  resource_type: string
  source: string
  observed_at: string | null
  received_at: string
  count: number | null
  operational_status: OperationalStatus
  data_quality: DataQuality
}

export interface Hospital {
  id: UUID
  fixture_key: string
  display_name: string
  lat: number
  lon: number
  stabilization_status: StabilizationStatus
  simulated: boolean
  capabilities: CapabilitySummary[]
  resource_capacities: ResourceCapacitySummary[]
  latest_readiness: ReadinessSummary[]
}

export interface ReadinessReportRequest {
  resource_type: string
  source_event_id: string
  source_version: number
  expected_capacity_version?: number
  observed_at: string | null
  count: number | null
  operational_status: OperationalStatus
  simulated: boolean
}

export interface ReadinessReportResponse {
  id: UUID
  disposition: string
  message: string
}

export interface HospitalRequestListItem {
  id: UUID
  incident_id: UUID
  destination_revision: number
  state: RequestState
  kind: RequestKind
  bundle: Record<string, number>
  expires_at: string
  offer_expires_at: string | null
  created_at: string
  version: number
  reason_code?: string | null
}

// Events
export interface IncidentEvent {
  incident_id: UUID
  sequence: number
  event_type: string
  state_version: number
  created_at: string
  payload: Record<string, any>
}

export interface EventsListResponse {
  events: IncidentEvent[]
  next_sequence: number | null
}

// Common
export interface IncidentSnapshot {
  incident: Incident
  events: IncidentEvent[]
  next_sequence: number
  snapshot_at: string
  requests?: Request[]
  active_hold?: Hold | null
  latest_rank?: RankResponse | null
}

export interface PreAlert {
  incident_id: UUID
  pathway_code: string
  acuity_code: string
  vitals: Record<string, number> | null
  observed_at: string
}

export interface DemoEvidence {
  demo_mode: boolean
  facility_count: number
  event_counts: { event_type: string; count: number }[]
  audit_count: number
  scenarios: { id: string; name: string; description: string }[]
}

export interface ErrorDetail {
  code: string
  message: string
  correlation_id: string
  retryable: boolean
  details?: Record<string, any>
}

export interface ErrorResponse {
  error: ErrorDetail
  demo_mode: boolean
}

export interface DemoModeResponse {
  demo_mode: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  has_next: boolean
}