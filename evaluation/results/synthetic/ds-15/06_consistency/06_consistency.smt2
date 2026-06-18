; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_temperature () Real)
(declare-fun battery_pack_temperature () Real)
(declare-fun brake_actuator_clamping_load () Real)
(declare-fun brake_force () Real)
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
(declare-fun brake_pedal_force () Real)
(assert (= brake_pedal_force brake_force))
(assert (= wheel_speed_sensor_velocity wheel_rotational_speed))
(assert (= battery_pack_temperature accumulator_temperature))

; ===== Document: MRS =====
; id=2a3c2832-c4e0-43a1-a231-e40e796c9bc4, name=MRS-002
(assert (! (>= steering_rack_turning_angle 30.0) :named MRS_MRS_002))
; id=18f6f4e0-ef4e-4880-b77b-9e8fb25c044b, name=MRS-003
(assert (! (<= engine_mount_vibration 20.0) :named MRS_MRS_003))
; id=35d81e27-9c90-4c0c-b439-9dc9c9bb5f71, name=MRS-004
(assert (! (= transmission_output_torque 300.0) :named MRS_MRS_004))
; id=d652ff1d-a150-444f-b3e2-c390f6bf9e11, name=MRS-005
(assert (! (>= hydraulic_line_pressure 8.0) :named MRS_MRS_005))

; ===== Document: ERS =====
; id=56542485-5502-4f4f-80e1-bf45d0c0e4a5, name=ERS-001
(assert (! (>= brake_actuator_clamping_load 600.0) :named ERS_ERS_001))
; id=fc673dd5-a14d-4f45-9d42-39d02c159cff, name=ERS-002
(assert (! (= motor_controller_supply_voltage 400.0) :named ERS_ERS_002))
; id=de15bb54-e13a-43ea-93c8-5a7797739383, name=ERS-003
(assert (! (<= battery_pack_temperature 55.0) :named ERS_ERS_003))
; id=127bcf28-8a18-4a29-9192-2c5c4646b98f, name=ERS-004
(assert (! (<= inverter_phase_current 350.0) :named ERS_ERS_004))
; id=8fe8092f-e23f-41a9-b677-bf2a275657c4, name=ERS-005
(assert (! (<= wheel_speed_sensor_velocity 2200.0) :named ERS_ERS_005))

; ===== Document: SRS =====
; id=7ec529da-78fa-4733-92e6-fd2a3535e06e, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))
; id=32967569-0b64-46dd-8845-3d4e2ba40de4, name=SRS-002
(assert (! (<= wheel_rotational_speed 2000.0) :named SRS_SRS_002))
; id=daafdadf-0f39-4ca6-8093-a1e1b40edb31, name=SRS-003
(assert (! (> accumulator_temperature 60.0) :named SRS_SRS_003))
; id=46b287da-0e93-403d-b1d9-2a5e14f8d25c, name=SRS-004
(assert (! (<= longitudinal_acceleration 3.0) :named SRS_SRS_004))
; id=c4c0fb79-bcdd-417b-b90d-fb28bf66e070, name=SRS-005
(assert (! (= bus_voltage 410.0) :named SRS_SRS_005))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
