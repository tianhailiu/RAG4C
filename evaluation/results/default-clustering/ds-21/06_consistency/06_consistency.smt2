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
(declare-fun infotainment_application_boot_up_time () Real)
(declare-fun infotainment_system_power_on_time () Real)
(declare-fun lane_keeping_assist_steering_torque () Real)
(declare-fun motor_controller_efficiency () Real)
(declare-fun navigation_software_route_recalculation_time () Real)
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
(assert (= turning_radius road_curvature_radius))
(assert (= infotainment_system_power_on_time infotainment_application_boot_up_time))

; ===== Document: MRS =====
; id=ecb5a344-7dab-47ce-bc91-3d7881a3d717, name=MRS-002
(assert (! (< braking_distance 40.0) :named MRS_MRS_002))
; id=abc536dc-c4e8-4425-8224-dc6c9eacbbe1, name=MRS-003
(assert (! (=> (> steering_angle 0.0) (>= turning_radius 5.5)) :named MRS_MRS_003))
; id=1525b32e-8975-4d89-8cc3-3f97925fe23a, name=MRS-004
(assert (! (>= trunk_volume 450.0) :named MRS_MRS_004))
; id=c5cdcc59-6471-47af-acca-cd35062caf19, name=MRS-005
(assert (! (>= ride_height_clearance 140.0) :named MRS_MRS_005))
; id=2fa7cc37-de3d-4eb3-9fa7-7b58591e6d84, name=MRS-006
(assert (! (<= axle_load_front 950.0) :named MRS_MRS_006))
; id=faa1c820-ae6c-4ca2-abd0-2224fdf86450, name=MRS-007
(assert (! (< door_opening_force 35.0) :named MRS_MRS_007))

; ===== Document: ERS =====
; id=4fe5bc77-9e78-4abb-b14d-a9e65da31a39, name=ERS-001
(assert (! (and (>= battery_voltage 11.5) (<= battery_voltage 14.8)) :named ERS_ERS_001))
; id=abfa43d0-bd51-4ac6-a6fb-e680e075afc5, name=ERS-002
(assert (! (>= alternator_output_current 120.0) :named ERS_ERS_002))
; id=dd156e66-145e-403f-a779-f3942184cbd2, name=ERS-003
(assert (! (>= headlamp_luminous_intensity 1200.0) :named ERS_ERS_003))
; id=bf2a0ac0-2a7a-4b8d-8139-ab967102a522, name=ERS-004
(assert (! (< ecu_power_consumption 50.0) :named ERS_ERS_004))
; id=05a912c0-60bc-45f3-90c1-5cc28a3d5783, name=ERS-005
(assert (! (< infotainment_system_power_on_time 3.0) :named ERS_ERS_005))
; id=256b7f85-6468-4ffe-b27b-a2563626ab1f, name=ERS-006
(assert (! (> motor_controller_efficiency 92.0) :named ERS_ERS_006))
; id=fc2c7a24-e3b7-4728-bab8-f88aab0b5fb2, name=ERS-007
(assert (! (>= rear_camera_supply_voltage 9.0) :named ERS_ERS_007))

; ===== Document: SRS =====
; id=0a854122-fae9-40d6-9c57-02681b5cbd64, name=SRS-001
(assert (! (>= adaptive_cruise_control_time_gap 2.0) :named SRS_SRS_001))
; id=c2095694-11e1-4a2b-8dbe-765e94537bfb, name=SRS-002
(assert (! (<= lane_keeping_assist_steering_torque 5.0) :named SRS_SRS_002))
; id=12d8c431-76d4-4bcd-ac07-45b4338dc006, name=SRS-003
(assert (! (> infotainment_application_boot_up_time 5.0) :named SRS_SRS_003))
; id=1424c4ad-3133-42d3-930d-d012d7a71976, name=SRS-004
(assert (! (<= vehicle_speed 210.0) :named SRS_SRS_004))
; id=6e19a8d6-ed5b-42a0-9269-d9e706868da6, name=SRS-005
(assert (! (>= diagnostic_system_fault_codes 2000.0) :named SRS_SRS_005))
; id=850daa56-05b3-40eb-8192-0cd323a99b1d, name=SRS-006
(assert (! (< navigation_software_route_recalculation_time 8.0) :named SRS_SRS_006))
; id=68bf09bd-0d20-45f8-a0b6-01fbcee1273d, name=SRS-007
(assert (! (=> (< road_curvature_radius 90.0) (not (> autopilot_engage 0.0))) :named SRS_SRS_007))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
