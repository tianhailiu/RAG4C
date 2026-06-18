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
; id=5238bdc5-3b56-4d8e-814f-bbc14421446f, name=MRS-001
(assert (! (>= brake_disc_thickness 25.0) :named MRS_MRS_001))
; id=e7408d51-f4e7-4f8d-bd3f-15a4ba42e161, name=MRS-002
(assert (! (<= steering_column_torque 150.0) :named MRS_MRS_002))

; ===== Document: ERS =====
; id=3baa0e20-e930-41d9-bc74-6a228ee99f79, name=ERS-001
(assert (! (<= braking_rotor_thickness 20.0) :named ERS_ERS_001))
; id=57eec685-9a52-4281-823d-b8f7c468e983, name=ERS-002
(assert (! (>= battery_voltage 12.0) :named ERS_ERS_002))

; ===== Document: SRS =====
; id=40246d8e-1620-4a2b-b298-95cfb2d4c1f2, name=SRS-001
(assert (! (<= diagnostic_response_time 50.0) :named SRS_SRS_001))
; id=9c9cf9bc-75c7-4110-b2e7-9b8563d97697, name=SRS-002
(assert (! (>= onboard_communication_bandwidth 100.0) :named SRS_SRS_002))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
