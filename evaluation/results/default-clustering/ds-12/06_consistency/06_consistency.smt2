; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_temperature () Real)
(declare-fun battery_pack_temperature () Real)
(declare-fun brake_actuator_clamping_load () Real)
(declare-fun brake_force () Real)
(declare-fun engine_mount_vibration () Real)
(declare-fun inverter_phase_current () Real)
(declare-fun longitudinal_acceleration () Real)
(declare-fun motor_controller_voltage () Real)
(declare-fun steering_rack_turning_angle () Real)
(declare-fun transmission_output_torque () Real)
(declare-fun wheel_rotational_speed () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= brake_force brake_actuator_clamping_load))
(declare-fun brake_pedal_force () Real)
(assert (= brake_pedal_force brake_actuator_clamping_load))
(assert (= battery_pack_temperature accumulator_temperature))

; ===== Document: MRS =====
; id=3d6b9426-e887-4ca3-aee9-0852def6eaf5, name=MRS-002
(assert (! (>= steering_rack_turning_angle 30.0) :named MRS_MRS_002))
; id=4df51c7e-5cae-4de6-bb8c-41bebc31ed68, name=MRS-003
(assert (! (<= engine_mount_vibration 20.0) :named MRS_MRS_003))
; id=a18f1085-103f-444b-9c82-3c0dff28fe7f, name=MRS-004
(assert (! (= transmission_output_torque 300.0) :named MRS_MRS_004))

; ===== Document: ERS =====
; id=0b702957-c0db-4980-8375-b773351bde58, name=ERS-001
(assert (! (>= brake_actuator_clamping_load 600.0) :named ERS_ERS_001))
; id=2b022ac7-1251-469d-9dae-2a2fc36cc1d2, name=ERS-002
(assert (! (= motor_controller_voltage 400.0) :named ERS_ERS_002))
; id=5c85d9df-93cd-4957-9f46-6ae9683be33e, name=ERS-003
(assert (! (<= battery_pack_temperature 55.0) :named ERS_ERS_003))
; id=9dbe211e-375b-4ee4-8a9e-3c276359d282, name=ERS-004
(assert (! (<= inverter_phase_current 350.0) :named ERS_ERS_004))

; ===== Document: SRS =====
; id=f9712276-e99b-430d-b113-f16b3be59306, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))
; id=f6b99603-a6db-4d58-8c23-84931f1fa280, name=SRS-002
(assert (! (<= wheel_rotational_speed 2000.0) :named SRS_SRS_002))
; id=58691a63-d53b-4095-8e8a-2acf59828a44, name=SRS-003
(assert (! (> accumulator_temperature 60.0) :named SRS_SRS_003))
; id=ca14cab6-4600-42f6-83ea-be9e7c6b43af, name=SRS-004
(assert (! (<= longitudinal_acceleration 3.0) :named SRS_SRS_004))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
