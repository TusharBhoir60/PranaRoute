"""Initial schema

Revision: 0001
Create all core tables: users, crews, crew_members, facilities, capabilities,
resource_capacities, readiness_reports, incidents, clinical_payloads,
rank_snapshots, requests, holds, hold_allocations, incident_events,
outbox, idempotency_records, audit.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import uuid

# revision identifiers, used by Alembic.
revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # users
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('login', sa.String(length=100), unique=True, nullable=False, index=True),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False, index=True),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('active', sa.Boolean(), default=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # crews
    op.create_table(
        'crews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('demo_label', sa.String(length=100), unique=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # crew_members
    op.create_table(
        'crew_members',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('crew_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('crews.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('active', sa.Boolean(), default=True, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('crew_id', 'user_id', name='uq_crew_member'),
    )
    op.create_index('ix_crew_members_user_id', 'crew_members', ['user_id'])

    # facilities
    op.create_table(
        'facilities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('fixture_key', sa.String(length=50), unique=True, nullable=False, index=True),
        sa.Column('display_name', sa.String(length=200), nullable=False),
        sa.Column('lat', sa.Numeric(), nullable=False),
        sa.Column('lon', sa.Numeric(), nullable=False),
        sa.Column('stabilization_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('simulated', sa.Boolean(), default=True, nullable=False),
        sa.Column('registry_id', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint('lat >= -90 AND lat <= 90', name='ck_facility_lat'),
        sa.CheckConstraint('lon >= -180 AND lon <= 180', name='ck_facility_lon'),
    )

    # capabilities
    op.create_table(
        'capabilities',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('service_code', sa.String(length=50), nullable=False),
        sa.Column('exists_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('staffed_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('equipment_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('operational_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('source', sa.String(length=30), nullable=False),
        sa.Column('version', sa.Integer(), default=1, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('facility_id', 'service_code', name='uq_facility_service'),
    )
    op.create_index('ix_capabilities_facility_service', 'capabilities', ['facility_id', 'service_code'])

    # resource_capacities
    op.create_table(
        'resource_capacities',
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('resource_type', sa.String(length=50), nullable=False),
        sa.Column('staffed_free_count', sa.Integer(), default=0, nullable=False),
        sa.Column('operational_status', sa.String(length=20), default='UNKNOWN', nullable=False),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('report_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('readiness_reports.id', ondelete='SET NULL'), nullable=True),
        sa.Column('version', sa.Integer(), default=1, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('facility_id', 'resource_type', name='uq_facility_resource'),
        sa.CheckConstraint('staffed_free_count >= 0', name='ck_resource_capacity_nonneg'),
    )
    op.create_index('ix_resource_capacities_facility_resource', 'resource_capacities', ['facility_id', 'resource_type'])

    # readiness_reports
    op.create_table(
        'readiness_reports',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('resource_type', sa.String(length=50), nullable=False, index=True),
        sa.Column('source', sa.String(length=30), nullable=False),
        sa.Column('source_event_id', sa.String(length=100), nullable=False),
        sa.Column('source_version', sa.Integer(), default=1, nullable=False),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('reporting_actor', sa.String(length=100), nullable=False),
        sa.Column('count', sa.Integer(), nullable=True),
        sa.Column('operational_status', sa.String(length=20), nullable=False),
        sa.Column('simulated', sa.Boolean(), default=True, nullable=False),
        sa.Column('disposition', sa.String(length=20), default='ACCEPTED', nullable=False),
        sa.Column('correction_of', postgresql.UUID(as_uuid=True), sa.ForeignKey('readiness_reports.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('source_event_id', name='uq_readiness_source_event'),
    )
    op.create_index('ix_readiness_reports_facility_resource_observed', 'readiness_reports', ['facility_id', 'resource_type', 'observed_at'])

    # incidents
    op.create_table(
        'incidents',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('crew_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('crews.id', ondelete='RESTRICT'), nullable=False, index=True),
        sa.Column('state', sa.String(length=20), default='CREATED', nullable=False, index=True),
        sa.Column('destination_facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='SET NULL'), nullable=True, index=True),
        sa.Column('destination_revision', sa.Integer(), default=0, nullable=False),
        sa.Column('state_version', sa.Integer(), default=1, nullable=False),
        sa.Column('fmc_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('location_ref', sa.String(length=200), nullable=False),
        sa.Column('simulated', sa.Boolean(), default=True, nullable=False),
        sa.Column('arrived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('handed_over_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_incidents_crew_state', 'incidents', ['crew_id', 'state'])
    op.create_index('ix_incidents_destination_state', 'incidents', ['destination_facility_id', 'state'])

    # clinical_payloads
    op.create_table(
        'clinical_payloads',
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), primary_key=True, nullable=False),
        sa.Column('pathway_code', sa.String(length=50), nullable=False),
        sa.Column('acuity_code', sa.String(length=50), nullable=False),
        sa.Column('age_band', sa.String(length=20), nullable=True),
        sa.Column('vitals', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('observed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('purge_at', sa.DateTime(timezone=True), nullable=True, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # rank_snapshots
    op.create_table(
        'rank_snapshots',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('destination_revision', sa.Integer(), nullable=False),
        sa.Column('input_version_refs', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('ruleset_version', sa.String(length=50), nullable=False),
        sa.Column('policy_version', sa.String(length=50), nullable=False),
        sa.Column('ranked', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('excluded', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('computed_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_rank_snapshots_incident_revision', 'rank_snapshots', ['incident_id', 'destination_revision'])

    # requests
    op.create_table(
        'requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False, index=True),
        sa.Column('destination_revision', sa.Integer(), nullable=False),
        sa.Column('state', sa.String(length=30), default='PENDING', nullable=False, index=True),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('bundle', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('offer_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('version', sa.Integer(), default=1, nullable=False),
        sa.Column('reason_code', sa.String(length=50), nullable=True),
        sa.Column('responded_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('response_actor', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_requests_incident_pending_unique', 'requests', ['incident_id'], unique=True, postgresql_where="state = 'PENDING'")
    op.create_index('ix_requests_facility_state_expires', 'requests', ['facility_id', 'state', 'expires_at'])

    # holds
    op.create_table(
        'holds',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False, index=True),
        sa.Column('request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('requests.id', ondelete='RESTRICT'), nullable=False, unique=True),
        sa.Column('state', sa.String(length=20), default='ACTIVE', nullable=False, index=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column('version', sa.Integer(), default=1, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('risk_at_risk', sa.Boolean(), default=False, nullable=False),
        sa.Column('reconciled_risk', sa.Boolean(), nullable=True),
    )
    op.create_index('ix_holds_incident_active_unique', 'holds', ['incident_id'], unique=True, postgresql_where="state = 'ACTIVE'")
    op.create_index('ix_holds_facility_state_expires', 'holds', ['facility_id', 'state', 'expires_at'])

    # hold_allocations
    op.create_table(
        'hold_allocations',
        sa.Column('hold_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('holds.id', ondelete='CASCADE'), nullable=False),
        sa.Column('facility_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('resource_type', sa.String(length=50), nullable=False),
        sa.Column('units', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('hold_id'),
        sa.UniqueConstraint('hold_id', 'resource_type', name='uq_hold_resource'),
        sa.CheckConstraint('units > 0', name='ck_hold_allocation_units_positive'),
    )

    # incident_events
    op.create_table(
        'incident_events',
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), primary_key=True, nullable=False),
        sa.Column('sequence', sa.Integer(), primary_key=True, nullable=False),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('state_version', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    )
    op.create_index('ix_incident_events_incident_sequence', 'incident_events', ['incident_id', 'sequence'])

    # outbox
    op.create_table(
        'outbox',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('incident_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('sequence', sa.Integer(), nullable=False, index=True),
        sa.Column('attempts', sa.Integer(), default=0, nullable=False),
        sa.Column('delivered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=True, index=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint('incident_id', 'sequence', name='uq_outbox_event'),
    )
    op.create_index('ix_outbox_undelivered', 'outbox', ['next_attempt_at'], postgresql_where="delivered_at IS NULL")

    # idempotency_records
    op.create_table(
        'idempotency_records',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('operation', sa.String(length=50), nullable=False),
        sa.Column('target_key', sa.String(length=100), nullable=False),
        sa.Column('key', sa.String(length=100), nullable=False),
        sa.Column('request_hash', sa.String(length=64), nullable=False),
        sa.Column('result_code', sa.String(length=50), nullable=False),
        sa.Column('response', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False, index=True),
    )
    op.create_index('ix_idempotency_expires', 'idempotency_records', ['expires_at'])
    op.create_unique_constraint('uq_idempotency', 'idempotency_records', ['actor_id', 'operation', 'target_key', 'key'])

    # audit
    op.create_table(
        'audit',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
        sa.Column('actor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('target_type', sa.String(length=50), nullable=False),
        sa.Column('target_ref', sa.String(length=100), nullable=False),
        sa.Column('reason_code', sa.String(length=50), nullable=True),
        sa.Column('ruleset_version', sa.String(length=50), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False, index=True),
    )
    op.create_index('ix_audit_actor_created', 'audit', ['actor_id', 'created_at'])
    op.create_index('ix_audit_target', 'audit', ['target_type', 'target_ref'])


def downgrade() -> None:
    op.drop_table('audit')
    op.drop_table('idempotency_records')
    op.drop_table('outbox')
    op.drop_table('incident_events')
    op.drop_table('hold_allocations')
    op.drop_table('holds')
    op.drop_table('requests')
    op.drop_table('rank_snapshots')
    op.drop_table('clinical_payloads')
    op.drop_table('incidents')
    op.drop_table('readiness_reports')
    op.drop_table('resource_capacities')
    op.drop_table('capabilities')
    op.drop_table('facilities')
    op.drop_table('crew_members')
    op.drop_table('crews')
    op.drop_table('users')