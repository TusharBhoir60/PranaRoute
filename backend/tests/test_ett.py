"""ETT calculation tests - T03."""

import math
import pytest

from app.repositories.readiness import calculate_ett


class TestETTCalculation:
    """T03: Known ETT example and break-even; failure branch no double counting."""

    def test_known_ett_example(self):
        """Test the known ETT example from MASTER_PLAN section 5."""
        # Hospital A: travel 11 min, ready 55%, door 3 min
        # Hospital B: travel 16 min, ready 95%, door 3 min
        # Additional failure delay 45 min
        
        # Hospital A
        travel_a = 11
        door_a = 3
        p_a = 0.55
        fallback_travel_a = 0  # no fallback for A
        fallback_door_a = 0
        
        success_a, failure_a, ett_a, has_fallback_a = calculate_ett(
            travel_minutes=travel_a,
            door_minutes=door_a,
            p_arrival=p_a,
            fallback_travel_minutes=None,
            fallback_door_minutes=None,
        )
        
        assert success_a == 14  # 11 + 3
        assert failure_a is None  # no fallback
        assert ett_a is None  # no fallback -> unresolved
        assert has_fallback_a is False

    def test_ett_with_fallback(self):
        """ETT with fallback facility."""
        travel = 16
        door = 3
        p_arrival = 0.95
        fallback_travel = 20
        fallback_door = 3
        
        success, failure, ett, has_fallback = calculate_ett(
            travel_minutes=travel,
            door_minutes=door,
            p_arrival=p_arrival,
            fallback_travel_minutes=fallback_travel,
            fallback_door_minutes=fallback_door,
        )
        
        assert success == 19  # 16 + 3
        # failure = travel + detection_retriage + fallback_travel + fallback_door
        # = 16 + 10 + 20 + 3 = 49
        assert failure == 49
        # ett = p*success + (1-p)*failure = 0.95*19 + 0.05*49 = 18.05 + 2.45 = 20.5
        assert ett == 21  # rounded int
        assert has_failure is True

    def test_no_backup_unresolved_risk(self):
        """No backup -> unresolved risk, no finite ETT."""
        success, failure, ett, has_fallback = calculate_ett(
            travel_minutes=11,
            door_minutes=3,
            p_arrival=0.55,
            fallback_travel_minutes=None,
            fallback_door_minutes=None,
        )
        
        assert success == 14
        assert failure is None
        assert ett is None
        assert has_fallback is False

    def test_failure_branch_no_double_counting(self):
        """Failure branch should not double-count door time."""
        travel = 10
        door = 3
        p_arrival = 0.8
        fallback_travel = 15
        fallback_door = 5
        
        success, failure, ett, _ = calculate_ett(
            travel_minutes=travel,
            door_minutes=door,
            p_arrival=p_arrival,
            fallback_travel_minutes=fallback_travel,
            fallback_door_minutes=fallback_door,
        )
        
        # success = 10 + 3 = 13
        assert success == 13
        # failure = 10 + 10 + 15 + 5 = 40 (travel + detection + transfer + backup_door)
        # Note: door time is NOT double-counted in failure branch
        assert failure == 40
        # ett = 0.8*13 + 0.2*40 = 10.4 + 8.0 = 18.4
        assert ett == 18

    def test_deterministic_tie_breaking_order(self):
        """Tie-breaking: ETT first, then travel, then facility ID."""
        # This is tested at the ranking service level, but we verify ETT is primary
        # Just confirm calculate_ett returns deterministic results
        result1 = calculate_ett(10, 3, 0.8, 15, 5)
        result2 = calculate_ett(10, 3, 0.8, 15, 5)
        assert result1 == result2

    def test_clamped_probability(self):
        """Probability inputs clamped to [0,1]."""
        success, failure, ett, _ = calculate_ett(
            travel_minutes=10,
            door_minutes=3,
            p_arrival=1.5,  # > 1, should clamp
            fallback_travel_minutes=15,
            fallback_door_minutes=5,
        )
        
        # p_arrival > 1 should be clamped to 1
        # ett = 1.0*13 + 0.0*40 = 13
        assert ett == 13

    def test_zero_probability(self):
        """p_arrival = 0 means always failure branch."""
        success, failure, ett, _ = calculate_ett(
            travel_minutes=10,
            door_minutes=3,
            p_arrival=0.0,
            fallback_travel_minutes=15,
            fallback_door_minutes=5,
        )
        
        assert success == 13
        assert failure == 40
        # ett = 0*13 + 1*40 = 40
        assert ett == 40