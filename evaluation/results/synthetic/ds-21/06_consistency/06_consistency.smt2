; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun adaptive_cruise_control_time_gap () Real)
(declare-fun alternator_output_current () Real)
(declare-fun autopilot_engage () Real)
(declare-fun axle_load_front () Real)
(declare-fun battery_voltage () Real)
(declare-fun braking_distance () Real)
(declare-fun diagnostic_system_fault_codes () Real)
(declare-fun door_opening_force () Real)
(declare-fun ecu_power_consumption () Real)
(declare-fun headlamp_luminous_intensity () Real)
(declare-fun infotainment_boot_up_time () Real)
(declare-fun infotainment_power_on_time () Real)
(declare-fun lane_keeping_assist_steering_torque () Real)
(declare-fun motor_controller_efficiency () Real)
(declare-fun navigation_recalculation_time () Real)
(declare-fun rear_camera_supply_voltage () Real)
(declare-fun ride_height_clearance () Real)
(declare-fun road_curvature_radius () Real)
(declare-fun steering_angle () Real)
(declare-fun trunk_volume () Real)
(declare-fun turning_radius () Real)
(declare-fun vehicle_speed () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= infotainment_power_on_time infotainment_boot_up_time))
(assert (= navigation_recalculation_time infotainment_boot_up_time))

; ===== Document: MRS =====
; id=2dea3dcb-ca96-4e2e-ac33-27d71bc259ea, name=MRS-002
(assert (! (< braking_distance 40.0) :named MRS_MRS_002))
; id=33732fa8-de1a-4170-8de9-103c1116e5df, name=MRS-003
(assert (! (=> (> steering_angle 0.0) (>= turning_radius 5.5)) :named MRS_MRS_003))
; id=377cea52-879a-418f-9500-6556b595c3df, name=MRS-004
(assert (! (>= trunk_volume 450.0) :named MRS_MRS_004))
; id=3910d50b-292f-4630-a6d7-760325308a2e, name=MRS-005
(assert (! (>= ride_height_clearance 140.0) :named MRS_MRS_005))
; id=8417e2c9-462a-40c6-b9e0-55ac913771eb, name=MRS-006
(assert (! (<= axle_load_front 950.0) :named MRS_MRS_006))
; id=8978b0fd-7c97-4b32-9043-edd496b73b3b, name=MRS-007
(assert (! (< door_opening_force 35.0) :named MRS_MRS_007))

; ===== Document: ERS =====
; id=f598fb39-6f78-4780-8fbe-388613f2010f, name=ERS-001
(assert (! (and (>= battery_voltage 11.5) (<= battery_voltage 14.8)) :named ERS_ERS_001))
; id=8d8249c5-ddfb-4576-9dc2-285e7a902848, name=ERS-002
(assert (! (>= alternator_output_current 120.0) :named ERS_ERS_002))
; id=d0cd6595-0c8f-4129-8c62-aa29b03e4a1f, name=ERS-003
(assert (! (>= headlamp_luminous_intensity 1200.0) :named ERS_ERS_003))
; id=afb42aa6-ab38-4c27-be8c-5f8ad05c6be2, name=ERS-004
(assert (! (< ecu_power_consumption 50.0) :named ERS_ERS_004))
; id=ab422142-06fb-4b8c-bc33-34ff65922c37, name=ERS-005
(assert (! (< infotainment_power_on_time 3.0) :named ERS_ERS_005))
; id=4aa17f2b-cf5d-4cfc-8731-d843402e5102, name=ERS-006
(assert (! (> motor_controller_efficiency 92.0) :named ERS_ERS_006))
; id=80aef0a1-3684-4652-b64c-be7d111713ea, name=ERS-007
(assert (! (>= rear_camera_supply_voltage 9.0) :named ERS_ERS_007))

; ===== Document: SRS =====
; id=862fbcc5-6eeb-496e-8b5e-747b4ddddfa4, name=SRS-001
(assert (! (>= adaptive_cruise_control_time_gap 2.0) :named SRS_SRS_001))
; id=114faa3f-3c75-4a37-957a-791d39c95b04, name=SRS-002
(assert (! (<= lane_keeping_assist_steering_torque 5.0) :named SRS_SRS_002))
; id=90b252d4-63ed-43d7-8c9c-bc303852dad3, name=SRS-003
(assert (! (> infotainment_boot_up_time 5.0) :named SRS_SRS_003))
; id=12867edf-a719-44a5-a3e3-5af7002c3e16, name=SRS-004
(assert (! (<= vehicle_speed 210.0) :named SRS_SRS_004))
; id=6dd4a516-6485-4502-9835-cebbf89e45f1, name=SRS-005
(assert (! (>= diagnostic_system_fault_codes 2000.0) :named SRS_SRS_005))
; id=c6b66ed4-bcaa-4813-8353-a89c9af220ba, name=SRS-006
(assert (! (< navigation_recalculation_time 8.0) :named SRS_SRS_006))
; id=5bd35bf1-1ad8-4649-b03c-11c2e59f9572, name=SRS-007
(assert (! (=> (>= road_curvature_radius 90.0) (> autopilot_engage 0.0)) :named SRS_SRS_007))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
