; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_temperature () Real)
(declare-fun battery_pack_temperature () Real)
(declare-fun brake_actuator_clamping_load () Real)
(declare-fun brake_force () Real)
(declare-fun brake_pedal_force () Real)
(declare-fun bus_voltage () Real)
(declare-fun engine_mount_vibration () Real)
(declare-fun hydraulic_line_pressure () Real)
(declare-fun inverter_phase_current () Real)
(declare-fun longitudinal_acceleration () Real)
(declare-fun motor_controller_supply_voltage () Real)
(declare-fun steering_rack_turning_angle () Real)
(declare-fun transmission_output_torque () Real)
(declare-fun wheel_rotational_speed () Real)
(declare-fun wheel_speed_sensor_velocity () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= brake_force brake_actuator_clamping_load))
(assert (= brake_pedal_force brake_actuator_clamping_load))
(assert (= wheel_speed_sensor_velocity wheel_rotational_speed))
(assert (= battery_pack_temperature accumulator_temperature))

; ===== Document: MRS =====
; id=a0b907bf-15b7-49d7-a1c3-edbe0677f7a4, name=MRS-001
(assert (! (<= brake_pedal_force 500.0) :named MRS_MRS_001))
; id=68770562-7349-4bfa-aeb5-3cc01fe5be04, name=MRS-002
(assert (! (>= steering_rack_turning_angle 30.0) :named MRS_MRS_002))
; id=4926b78f-cde9-493e-b91e-97ecb0e6e546, name=MRS-003
(assert (! (<= engine_mount_vibration 20.0) :named MRS_MRS_003))
; id=a60d2444-447e-4618-badc-9772bba06b45, name=MRS-004
(assert (! (= transmission_output_torque 300.0) :named MRS_MRS_004))
; id=15dab883-d764-4d5e-996d-63563c633834, name=MRS-005
(assert (! (>= hydraulic_line_pressure 8.0) :named MRS_MRS_005))

; ===== Document: ERS =====
; id=ea545a05-1d2e-40a3-80d4-585884fa0d62, name=ERS-001
(assert (! (>= brake_actuator_clamping_load 600.0) :named ERS_ERS_001))
; id=f4d85e0e-2dd5-40c0-8fff-3fc85d581779, name=ERS-002
(assert (! (= motor_controller_supply_voltage 400.0) :named ERS_ERS_002))
; id=6d19c446-e0c4-4049-83b8-fc531293783a, name=ERS-003
(assert (! (<= battery_pack_temperature 55.0) :named ERS_ERS_003))
; id=d8ce8029-c3aa-4d5b-898c-bc9ae3bffa50, name=ERS-004
(assert (! (<= inverter_phase_current 350.0) :named ERS_ERS_004))
; id=97b4b1f9-6064-4367-810f-f7f52916edc5, name=ERS-005
(assert (! (<= wheel_speed_sensor_velocity 2200.0) :named ERS_ERS_005))

; ===== Document: SRS =====
; id=3b212a46-1f9e-4882-a347-bb1d48669465, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))
; id=1471817a-24f6-4897-b23d-f406d30603fa, name=SRS-002
(assert (! (<= wheel_rotational_speed 2000.0) :named SRS_SRS_002))
; id=436ccbb3-84a9-42ef-aec9-dfe5b3acc225, name=SRS-003
(assert (! (> accumulator_temperature 60.0) :named SRS_SRS_003))
; id=969f82c8-a478-4116-831d-b67f92b3fa71, name=SRS-004
(assert (! (<= longitudinal_acceleration 3.0) :named SRS_SRS_004))
; id=8214e980-ce57-4bf5-946a-1b817ad07a8b, name=SRS-005
(assert (! (= bus_voltage 410.0) :named SRS_SRS_005))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
