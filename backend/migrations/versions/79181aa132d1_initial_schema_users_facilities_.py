"""Initial schema: users, facilities, incidents, requests, holds, events

Revision ID: 79181aa132d1
Revises:
Create Date: 2026-12-07 19:43:10.364886

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


# revision identifiers, used by Alembic.
revision: str = '79181aa132d1'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create tables - enum types will be created automatically by SQLAlchemy
    # when the first table using them is created

    op.create_table(
        'crews',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('demo_label', sa.String(100), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )

    op.create_table(
        'facilities',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('fixture_key', sa.String(50), nullable=False, unique=True),
        sa.Column('display_name', sa.String(200), nullable=False),
        sa.Column('lat', sa.Numeric, nullable=False),
        sa.Column('lon', sa.Numeric, nullable=False),
        sa.Column('stabilization_status', sa.Enum('CAPABLE', 'NOT_CAPABLE', 'UNKNOWN', name='stabilization_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('simulated', sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column('registry_id', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.CheckConstraint('lat >= -90 AND lat <= 90', name='ck_facility_lat'),
        sa.CheckConstraint('lon >= -180 AND lon <= 180', name='ck_facility_lon'),
    )
    op.create_index('ix_facilities_fixture_key', 'facilities', ['fixture_key'])

    op.create_table(
        'users',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('login', sa.String(100), nullable=False, unique=True),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('role', sa.Enum('CREW', 'DISPATCH', 'HOSPITAL', 'ADMIN', name='user_role', create_constraint=True), nullable=False),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='SET NULL'), nullable=True),
        sa.Column('active', sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
    )

    op.create_table(
        'crew_members',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('crew_id', PG_UUID(as_uuid=True), sa.ForeignKey('crews.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', PG_UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('active', sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('crew_id', 'user_id', name='uq_crew_members_crew_user'),
    )

    op.create_table(
        'capabilities',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('service_code', sa.String(50), nullable=False),
        sa.Column('exists_status', sa.Enum('EXISTS', 'NOT_EXISTS', 'UNKNOWN', name='service_exists_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('staffed_status', sa.Enum('STAFFED', 'NOT_STAFFED', 'UNKNOWN', name='staffed_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('equipment_status', sa.Enum('AVAILABLE', 'UNAVAILABLE', 'UNKNOWN', name='equipment_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('operational_status', sa.Enum('OPEN', 'CLOSED', 'DEGRADED', 'UNKNOWN', name='operational_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('observed_at', sa.DateTime(timezone=False), nullable=False),
        sa.Column('source', sa.Enum('INCIDENT_ACCEPTANCE', 'STAFF_PULSE', 'EXTERNAL_FEED', 'CREW_OBSERVATION', 'HISTORICAL_PRIOR', name='readiness_source', create_constraint=True), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('facility_id', 'service_code', name='uq_facility_service'),
    )
    op.create_index('ix_capabilities_facility_service', 'capabilities', ['facility_id', 'service_code'])

    op.create_table(
        'readiness_reports',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('resource_type', sa.String(50), nullable=False),
        sa.Column('source', sa.Enum('INCIDENT_ACCEPTANCE', 'STAFF_PULSE', 'EXTERNAL_FEED', 'CREW_OBSERVATION', 'HISTORICAL_PRIOR', name='readiness_source', create_constraint=True), nullable=False),
        sa.Column('source_event_id', sa.String(100), nullable=False, unique=True),
        sa.Column('source_version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('observed_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('received_at', sa.DateTime(timezone=False), server_default=sa.func.now(), nullable=False),
        sa.Column('reporting_actor', sa.String(100), nullable=False),
        sa.Column('count', sa.Integer, nullable=True),
        sa.Column('operational_status', sa.Enum('OPEN', 'CLOSED', 'DEGRADED', 'UNKNOWN', name='operational_status', create_constraint=True), nullable=False),
        sa.Column('simulated', sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column('disposition', sa.Enum('ACCEPTED', 'IGNORED', 'CONFLICT', 'REJECTED', name='readiness_disposition', create_constraint=True), nullable=False, server_default='ACCEPTED'),
        sa.Column('correction_of', PG_UUID(as_uuid=True), sa.ForeignKey('readiness_reports.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
    )
    op.create_index('ix_readiness_reports_facility_resource_observed', 'readiness_reports', ['facility_id', 'resource_type', 'observed_at'])

    op.create_table(
        'incidents',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('crew_id', PG_UUID(as_uuid=True), sa.ForeignKey('crews.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('state', sa.Enum('CREATED', 'EN_ROUTE', 'ARRIVED', 'HANDED_OVER', 'CANCELLED', name='incident_state', create_constraint=True), nullable=False, server_default='CREATED'),
        sa.Column('destination_facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='SET NULL'), nullable=True),
        sa.Column('destination_revision', sa.Integer, nullable=False, server_default='0'),
        sa.Column('state_version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('fmc_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('location_ref', sa.String(200), nullable=True),
        sa.Column('simulated', sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column('arrived_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('handed_over_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('cancelled_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('last_event_sequence', sa.Integer, nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.CheckConstraint('destination_revision >= 0', name='ck_incidents_dest_revision_positive'),
        sa.CheckConstraint('state_version >= 1', name='ck_incidents_state_version_positive'),
    )
    op.create_index('ix_incidents_crew_state', 'incidents', ['crew_id', 'state'])
    op.create_index('ix_incidents_destination_state', 'incidents', ['destination_facility_id', 'state'])

    op.create_table(
        'clinical_payloads',
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('pathway_code', sa.String(50), nullable=False),
        sa.Column('acuity_code', sa.String(50), nullable=False),
        sa.Column('age_band', sa.String(20), nullable=True),
        sa.Column('vitals', sa.JSON, nullable=True),
        sa.Column('observed_at', sa.DateTime(timezone=False), server_default=sa.func.now(), nullable=False),
        sa.Column('purge_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_clinical_payloads_purge_at', 'clinical_payloads', ['purge_at'])

    op.create_table(
        'rank_snapshots',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('destination_revision', sa.Integer, nullable=False, server_default='0'),
        sa.Column('input_version_refs', sa.JSON, nullable=False),
        sa.Column('ruleset_version', sa.String(100), nullable=False),
        sa.Column('policy_version', sa.String(100), nullable=False),
        sa.Column('ranked', sa.JSON, nullable=False),
        sa.Column('excluded', sa.JSON, nullable=False),
        sa.Column('computed_at', sa.DateTime(timezone=False), server_default=sa.func.now(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_rank_snapshots_incident', 'rank_snapshots', ['incident_id'])

    op.create_table(
        'requests',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('destination_revision', sa.Integer, nullable=False, server_default='0'),
        sa.Column('state', sa.Enum('PENDING', 'ACCEPTED_HELD', 'ACCEPTED_OFFER', 'REJECTED', 'TIMED_OUT', 'CANCELLED', 'CAPACITY_CONFLICT', name='request_state', create_constraint=True), nullable=False, server_default='PENDING'),
        sa.Column('kind', sa.Enum('SELECTED', 'ALTERNATE', name='request_kind', create_constraint=True), nullable=False),
        sa.Column('bundle', sa.JSON, nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=False), nullable=False),
        sa.Column('offer_expires_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('reason_code', sa.String(50), nullable=True),
        sa.Column('responded_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('response_actor', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
    )
    op.create_index('ix_requests_incident_id', 'requests', ['incident_id'])
    op.create_index('ix_requests_facility_id', 'requests', ['facility_id'])
    op.create_index('ix_requests_state', 'requests', ['state'])
    op.create_index('ix_requests_expires_at', 'requests', ['expires_at'])
    op.create_index('ix_requests_facility_state_expires', 'requests', ['facility_id', 'state', 'expires_at'])
    # Partial unique index for PENDING requests per incident
    op.execute("CREATE UNIQUE INDEX ix_requests_incident_pending_unique ON requests (incident_id) WHERE state = 'PENDING'")

    op.create_table(
        'resource_capacities',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='CASCADE'), nullable=False),
        sa.Column('resource_type', sa.String(50), nullable=False),
        sa.Column('staffed_free_count', sa.Integer, nullable=False, server_default='0'),
        sa.Column('operational_status', sa.Enum('OPEN', 'CLOSED', 'DEGRADED', 'UNKNOWN', name='operational_status', create_constraint=True), nullable=False, server_default='UNKNOWN'),
        sa.Column('observed_at', sa.DateTime(timezone=False), nullable=False),
        sa.Column('report_id', PG_UUID(as_uuid=True), sa.ForeignKey('readiness_reports.id', ondelete='SET NULL'), nullable=True),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('facility_id', 'resource_type', name='uq_facility_resource'),
        sa.CheckConstraint('staffed_free_count >= 0', name='ck_resource_capacity_nonneg'),
    )
    op.create_index('ix_resource_capacities_facility_resource', 'resource_capacities', ['facility_id', 'resource_type'])

    op.create_table(
        'holds',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('request_id', PG_UUID(as_uuid=True), sa.ForeignKey('requests.id', ondelete='RESTRICT'), nullable=False, unique=True),
        sa.Column('state', sa.Enum('ACTIVE', 'CONSUMED', 'RELEASED', 'EXPIRED', 'REVOKED', name='hold_state', create_constraint=True), nullable=False, server_default='ACTIVE'),
        sa.Column('expires_at', sa.DateTime(timezone=False), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('risk_at_risk', sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column('reconciled_risk', sa.Boolean, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.Column('version', sa.Integer, nullable=False, server_default='1'),
    )
    op.create_index('ix_holds_incident_id', 'holds', ['incident_id'])
    op.create_index('ix_holds_facility_id', 'holds', ['facility_id'])
    op.create_index('ix_holds_state', 'holds', ['state'])
    op.create_index('ix_holds_expires_at', 'holds', ['expires_at'])
    op.create_index('ix_holds_facility_state_expires', 'holds', ['facility_id', 'state', 'expires_at'])
    # Partial unique index for ACTIVE holds per incident
    op.execute("CREATE UNIQUE INDEX ix_holds_incident_active_unique ON holds (incident_id) WHERE state = 'ACTIVE'")

    op.create_table(
        'hold_allocations',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('hold_id', PG_UUID(as_uuid=True), sa.ForeignKey('holds.id', ondelete='CASCADE'), nullable=False),
        sa.Column('facility_id', PG_UUID(as_uuid=True), sa.ForeignKey('facilities.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('resource_type', sa.String(50), nullable=False),
        sa.Column('units', sa.Integer, nullable=False),
        sa.UniqueConstraint('hold_id', 'resource_type', name='uq_hold_resource'),
        sa.CheckConstraint('units > 0', name='ck_hold_allocation_units_positive'),
    )

    op.create_table(
        'incident_events',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sequence', sa.Integer, nullable=False),
        sa.Column('event_type', sa.String(100), nullable=False),
        sa.Column('state_version', sa.Integer, nullable=False),
        sa.Column('payload', sa.JSON, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('incident_id', 'sequence', name='uq_incident_events_incident_sequence'),
        sa.CheckConstraint('sequence > 0', name='ck_incident_events_sequence_positive'),
    )
    op.create_index('ix_incident_events_incident_sequence', 'incident_events', ['incident_id', 'sequence'])

    op.create_table(
        'outbox',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('incident_id', PG_UUID(as_uuid=True), sa.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False),
        sa.Column('sequence', sa.Integer, nullable=False),
        sa.Column('attempts', sa.Integer, nullable=False, server_default='0'),
        sa.Column('delivered_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('next_attempt_at', sa.DateTime(timezone=False), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('incident_id', 'sequence', name='uq_outbox_incident_sequence'),
    )
    op.create_index('ix_outbox_next_attempt', 'outbox', ['next_attempt_at'])
    op.create_index('ix_outbox_undelivered', 'outbox', ['delivered_at', 'attempts'])

    op.create_table(
        'idempotency_records',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('actor_id', PG_UUID(as_uuid=True), nullable=False),
        sa.Column('operation', sa.String(100), nullable=False),
        sa.Column('target_key', sa.String(200), nullable=False),
        sa.Column('key', sa.String(100), nullable=False),
        sa.Column('request_hash', sa.String(64), nullable=False),
        sa.Column('result_code', sa.Integer, nullable=False),
        sa.Column('response', sa.JSON, nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=False), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint('actor_id', 'operation', 'target_key', 'key', name='uq_idempotency_records_actor_op_target_key'),
        sa.CheckConstraint('result_code >= 100 AND result_code < 600', name='ck_idempotency_result_code'),
    )
    op.create_index('ix_idempotency_records_expires', 'idempotency_records', ['expires_at'])

    op.create_table(
        'audit',
        sa.Column('id', PG_UUID(as_uuid=True), primary_key=True),
        sa.Column('actor_id', PG_UUID(as_uuid=True), nullable=True),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('target_type', sa.String(100), nullable=False),
        sa.Column('target_ref', sa.String(200), nullable=False),
        sa.Column('reason_code', sa.String(50), nullable=True),
        sa.Column('ruleset_version', sa.String(100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index('ix_audit_actor_created', 'audit', ['actor_id', 'created_at'])
    op.create_index('ix_audit_target', 'audit', ['target_type', 'target_ref'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('audit')
    op.drop_table('idempotency_records')
    op.drop_table('outbox')
    op.drop_table('incident_events')
    op.drop_table('hold_allocations')
    op.drop_table('holds')
    op.drop_table('resource_capacities')
    op.drop_table('requests')
    op.drop_table('rank_snapshots')
    op.drop_table('clinical_payloads')
    op.drop_table('incidents')
    op.drop_table('readiness_reports')
    op.drop_table('capabilities')
    op.drop_table('crew_members')
    op.drop_table('users')
    op.drop_table('facilities')
    op.drop_table('crews')

    # Drop enum types - they will be dropped automatically when tables are dropped
    # But we need to explicitly drop them if they're not tied to any table
    op.execute("DROP TYPE IF EXISTS hold_state CASCADE")
    op.execute("DROP TYPE IF EXISTS request_kind CASCADE")
    op.execute("DROP TYPE IF EXISTS request_state CASCADE")
    op.execute("DROP TYPE IF EXISTS incident_state CASCADE")
    op.execute("DROP TYPE IF EXISTS readiness_disposition CASCADE")
    op.execute("DROP TYPE IF EXISTS readiness_source CASCADE")
    op.execute("DROP TYPE IF EXISTS operational_status CASCADE")
    op.execute("DROP TYPE IF EXISTS equipment_status CASCADE")
    op.execute("DROP TYPE IF EXISTS staffed_status CASCADE")
    op.execute("DROP TYPE IF EXISTS service_exists_status CASCADE")
    op.execute("DROP TYPE IF EXISTS stabilization_status CASCADE")
    op.execute("DROP TYPE IF EXISTS user_role CASCADE")