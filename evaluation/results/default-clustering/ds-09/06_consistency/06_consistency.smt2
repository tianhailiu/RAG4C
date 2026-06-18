; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun accumulator_voltage () Real)
(declare-fun braking_rotor_thickness () Real)
(declare-fun chassis_yield_strength () Real)
(declare-fun data_bus_throughput () Real)
(declare-fun diagnostic_response_time () Real)
(declare-fun ecu_cycle_time () Real)
(declare-fun electronic_control_unit_clock_frequency () Real)
(declare-fun steering_column_torque () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(declare-fun brake_disc_thickness () Real)
(assert (= braking_rotor_thickness brake_disc_thickness))
(assert (= electronic_control_unit_clock_frequency ecu_cycle_time))

; ===== Document: MRS =====
; id=a80f8f21-1f4c-4afd-92f2-4425b7fb7c5e, name=MRS-002
(assert (! (<= steering_column_torque 150.0) :named MRS_MRS_002))
; id=84f568b1-9453-4ec4-b1ce-aadd8512b658, name=MRS-003
(assert (! (>= chassis_yield_strength 250.0) :named MRS_MRS_003))

; ===== Document: ERS =====
; id=4603ff33-6ff1-4601-844c-4854e0b95d17, name=ERS-001
(assert (! (<= braking_rotor_thickness 20.0) :named ERS_ERS_001))
; id=d9b1c34e-155c-45ef-9e38-66909761c050, name=ERS-002
(assert (! (>= accumulator_voltage 12.0) :named ERS_ERS_002))
; id=7c403f2f-6b4d-49d7-8e3a-910772e30673, name=ERS-003
(assert (! (= electronic_control_unit_clock_frequency 200.0) :named ERS_ERS_003))

; ===== Document: SRS =====
; id=111be64f-9629-45d2-b3a9-ede0b12a6fcf, name=SRS-001
(assert (! (<= diagnostic_response_time 50.0) :named SRS_SRS_001))
; id=cd9e4c68-1e6e-4248-a75e-44af89d3f766, name=SRS-002
(assert (! (>= data_bus_throughput 100.0) :named SRS_SRS_002))
; id=34170ebc-ee0d-4a9b-be79-8e8332763d18, name=SRS-003
(assert (! (<= ecu_cycle_time 5.0) :named SRS_SRS_003))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
