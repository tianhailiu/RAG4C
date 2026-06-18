; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun airbag_deployment_time () Real)
(declare-fun alternator_output_current () Real)
(declare-fun battery_capacity () Real)
(declare-fun corrective_torque () Real)
(declare-fun following_distance () Real)
(declare-fun headlamp_power_consumption () Real)
(declare-fun infotainment_display_brightness () Real)
(declare-fun motor_torque_sensor () Real)
(declare-fun route_calculation_time () Real)
(declare-fun speedometer_refresh_rate () Real)
(declare-fun state_of_charge () Real)
(declare-fun steering_wheel_torque () Real)
(declare-fun stopping_distance () Real)
(declare-fun suspension_deflection () Real)
(declare-fun trunk_volume () Real)
(declare-fun vehicle_curb_weight () Real)
(declare-fun wheel_slip () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= steering_wheel_torque corrective_torque))

; ===== Document: MRS =====
; id=ebaa6946-0912-4b52-bcac-07ca96a91d84, name=MRS-002
(assert (! (>= trunk_volume 450.0) :named MRS_MRS_002))
; id=1fc817d3-56cc-432c-b943-71eafc5c7f1b, name=MRS-003
(assert (! (<= steering_wheel_torque 5.0) :named MRS_MRS_003))
; id=22b5d600-a43a-49d2-a377-4b28b87afb84, name=MRS-004
(assert (! (< stopping_distance 38.0) :named MRS_MRS_004))
; id=62f19e6b-671a-4349-a19b-592c2baf14ed, name=MRS-005
(assert (! (<= suspension_deflection 80.0) :named MRS_MRS_005))
; id=f31dc141-f614-4182-80a5-448274954db8, name=MRS-006
(assert (! (< vehicle_curb_weight 1600.0) :named MRS_MRS_006))

; ===== Document: ERS =====
; id=8afd3f4d-a1ec-409c-b478-4dd127cbfce3, name=ERS-001
(assert (! (<= headlamp_power_consumption 70.0) :named ERS_ERS_001))
; id=9afc8f2d-a2d8-4164-92d8-e1917d6da596, name=ERS-002
(assert (! (>= infotainment_display_brightness 500.0) :named ERS_ERS_002))
; id=43a83f6d-9561-4f29-ba99-be7997178c18, name=ERS-003
(assert (! (>= battery_capacity 55.0) :named ERS_ERS_003))
; id=0402ad00-149a-4d88-aeea-15b2ed4ce6be, name=ERS-004
(assert (! (>= alternator_output_current 120.0) :named ERS_ERS_004))
; id=023c654d-80c3-403e-92f6-065aa1a4f49e, name=ERS-005
(assert (! (<= motor_torque_sensor 4.8) :named ERS_ERS_005))
; id=a1105747-8b7f-4e9a-8413-1c8caa125273, name=ERS-006
(assert (! (<= airbag_deployment_time 20.0) :named ERS_ERS_006))

; ===== Document: SRS =====
; id=f82fa0e5-7ec1-4f2a-aee4-133114fd7864, name=SRS-001
(assert (! (> following_distance 2.0) :named SRS_SRS_001))
; id=b3ccd166-a082-4c24-91cc-4ab2dc06d2f4, name=SRS-002
(assert (! (< route_calculation_time 4.0) :named SRS_SRS_002))
; id=3b8c8a73-3679-457d-96f6-3096eadeb79a, name=SRS-003
(assert (! (> wheel_slip 5.0) :named SRS_SRS_003))
; id=bd2be68d-e5a2-477c-ab5d-9330aae4cff5, name=SRS-004
(assert (! (<= speedometer_refresh_rate 100.0) :named SRS_SRS_004))
; id=68f564c6-cd1b-416f-b43a-ba13a6e6eb45, name=SRS-005
(assert (! (> state_of_charge 20.0) :named SRS_SRS_005))
; id=fe98b41b-0bce-4598-a10b-6878abda9249, name=SRS-006
(assert (! (>= corrective_torque 6.0) :named SRS_SRS_006))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
