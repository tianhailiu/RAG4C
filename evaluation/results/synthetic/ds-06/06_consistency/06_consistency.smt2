; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun battery_voltage () Real)
(declare-fun brake_disc_thickness () Real)
(declare-fun braking_rotor_thickness () Real)
(declare-fun diagnostic_response_time () Real)
(declare-fun onboard_communication_bandwidth () Real)
(declare-fun steering_column_torque () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= braking_rotor_thickness brake_disc_thickness))

; ===== Document: MRS =====
; id=6f9130b8-2034-4055-a870-5090bae2f92f, name=MRS-001
(assert (! (>= brake_disc_thickness 25.0) :named MRS_MRS_001))
; id=317577bd-0347-4654-97a4-ada97d38efcf, name=MRS-002
(assert (! (<= steering_column_torque 150.0) :named MRS_MRS_002))

; ===== Document: ERS =====
; id=c9b20060-358c-4deb-a725-d495ab804efe, name=ERS-001
(assert (! (<= braking_rotor_thickness 20.0) :named ERS_ERS_001))
; id=6cd8a182-b7a3-4f1f-88d6-f1dfa4052ff8, name=ERS-002
(assert (! (>= battery_voltage 12.0) :named ERS_ERS_002))

; ===== Document: SRS =====
; id=e20d782f-a0be-42b7-9f9f-c1c17d6a7450, name=SRS-001
(assert (! (<= diagnostic_response_time 50.0) :named SRS_SRS_001))
; id=2a7ca133-25c0-45ae-a1de-12575d9bbc8a, name=SRS-002
(assert (! (>= onboard_communication_bandwidth 100.0) :named SRS_SRS_002))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
