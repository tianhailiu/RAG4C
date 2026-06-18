; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_temperature () Real)
(declare-fun battery_pack_temperature () Real)
(declare-fun brake_force () Real)
(declare-fun clamping_load () Real)
(declare-fun longitudinal_acceleration () Real)
(declare-fun phase_current () Real)
(declare-fun supply_voltage () Real)
(declare-fun torque () Real)
(declare-fun turning_angle () Real)
(declare-fun vibration_level () Real)
(declare-fun wheel_rotational_speed () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(declare-fun brake_pedal_force () Real)
(assert (= brake_pedal_force brake_force))
(assert (= battery_pack_temperature accumulator_temperature))

; ===== Document: MRS =====
; id=ebfe8aae-fc98-45b0-97c6-46018d0ecdcc, name=MRS-002
(assert (! (>= turning_angle 30.0) :named MRS_MRS_002))
; id=11c5d0d0-afa4-4818-af16-7bdc9ecc65c3, name=MRS-003
(assert (! (<= vibration_level 20.0) :named MRS_MRS_003))
; id=4beaa504-f9bd-4231-90ee-cb6196921e13, name=MRS-004
(assert (! (= torque 300.0) :named MRS_MRS_004))

; ===== Document: ERS =====
; id=2226c1cc-6bae-443e-a378-6ebc053e1bb0, name=ERS-001
(assert (! (>= clamping_load 600.0) :named ERS_ERS_001))
; id=35b29589-06d7-461d-a3e9-17db2b756304, name=ERS-002
(assert (! (= supply_voltage 400.0) :named ERS_ERS_002))
; id=aee03641-9550-4c15-ba27-b455e319ec9b, name=ERS-003
(assert (! (<= battery_pack_temperature 55.0) :named ERS_ERS_003))
; id=95b8ffb6-227e-4ba8-bfe2-7a22c2752578, name=ERS-004
(assert (! (<= phase_current 350.0) :named ERS_ERS_004))

; ===== Document: SRS =====
; id=15fca61e-248b-4b70-9b5c-34be77d30b46, name=SRS-001
(assert (! (<= brake_force 550.0) :named SRS_SRS_001))
; id=d204b5dc-12a3-4bfe-a447-2b7eb44bed30, name=SRS-002
(assert (! (<= wheel_rotational_speed 2000.0) :named SRS_SRS_002))
; id=7668416c-2815-4c41-a030-d579b65d24b9, name=SRS-003
(assert (! (> accumulator_temperature 60.0) :named SRS_SRS_003))
; id=b23bf5c6-2201-4e56-b2cb-b3ced97ad504, name=SRS-004
(assert (! (<= longitudinal_acceleration 3.0) :named SRS_SRS_004))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
