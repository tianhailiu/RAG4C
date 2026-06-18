; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-sort Enum 0)
(declare-const COMMUNICATION_INTERFACE Enum)
(declare-const MICROCONTROLLER_TYPE Enum)
(declare-const SOFTWARE_FUNCTIONS_INCLUDE Enum)
(declare-const TRANSISTOR_TYPE Enum)
(declare-fun ADAS_AD_function_availability () Real)
(declare-fun ADAS_AD_function_integrateability () Real)
(declare-fun ADAS_AD_function_signals_accessible () Real)
(declare-fun DEPLOYED () Real)
(declare-fun DIAGNOSTICS () Real)
(declare-fun DIGITAL () Enum)
(declare-fun FAULT_DETECTION () Real)
(declare-fun FREE () Real)
(declare-fun GAN_EMODE () Enum)
(declare-fun INFINEON_AURIX_3G_TC49X () Enum)
(declare-fun MATCH_HARDWARE_SETUP () Real)
(declare-fun MAX_ERROR () Real)
(declare-fun MINIMIZED () Real)
(declare-fun MIN_ACCURACY () Real)
(declare-fun MIN_MIOU () Real)
(declare-fun MULTIPHASE_MOTOR_CONTROL () Enum)
(declare-fun OCCUPIED () Real)
(declare-fun OPERATING_MODE () Enum)
(declare-fun OSI () Real)
(declare-fun OpenDrive () Real)
(declare-fun OpenScenario () Real)
(declare-fun REASONABLE_TIME () Real)
(declare-fun SIMILAR_TO_SIMULATION () Real)
(declare-fun TRUE () Real)
(declare-fun YES () Real)
(declare-fun ac_phase_currents_measured () Real)
(declare-fun ac_phase_currents_provided_to_microcontroller () Real)
(declare-fun ai_edge_platform () Real)
(declare-fun ai_model_returns_energy_consumption () Real)
(declare-fun ai_model_takes_distance () Real)
(declare-fun ai_model_takes_elevation_profile () Real)
(declare-fun ai_model_takes_speed () Real)
(declare-fun algorithm_power_efficiency () Real)
(declare-fun amberg_simulation () Real)
(declare-fun application_compatible_with_sw_framework () Real)
(declare-fun applied_to_ai_model () Real)
(declare-fun bandwidth () Real)
(declare-fun can_communication_interfaces () Real)
(declare-fun classical_foc_control_algorithm () Real)
(declare-fun common_data_format_agreed () Real)
(declare-fun communication_interfaces () Real)
(declare-fun control_board_included () Real)
(declare-fun coolant_provided_by_vehicle () Real)
(declare-fun cope_with_asynchronous_training () Real)
(declare-fun cope_with_update_periods () Real)
(declare-fun create_self_improving_generic_model () Real)
(declare-fun critical_virtual_testcase_parameters_identified () Real)
(declare-fun data_buffer_implemented () Real)
(declare-fun data_conversion_format () Real)
(declare-fun data_privacy_preserved () Real)
(declare-fun dc_voltage_measured () Real)
(declare-fun dedicated_microcontroller_core () Real)
(declare-fun defined_bandwidth () Real)
(declare-fun defined_number_of_users () Real)
(declare-fun defined_time_frame () Real)
(declare-fun demonstrator_vehicle_signals_accessible () Real)
(declare-fun detection_accuracy () Real)
(declare-fun deviation_detection_real_time () Real)
(declare-fun deviation_detection_simulation () Real)
(declare-fun display_size () Real)
(declare-fun ego_vehicle_signals_accessible () Real)
(declare-fun energy_consumption () Real)
(declare-fun energy_consumption_model_accuracy_sufficient () Real)
(declare-fun energy_prediction_done_in_cloud () Real)
(declare-fun energy_predictions_fast () Real)
(declare-fun enough_computing_power () Real)
(declare-fun enough_storage_space () Real)
(declare-fun evaluated_on_ai_model () Real)
(declare-fun expected_values_available () Real)
(declare-fun explainable_ai_methods () Real)
(declare-fun external_data_sources_used () Real)
(declare-fun federated_learning_system () Real)
(declare-fun find_balanced_solution () Real)
(declare-fun freedom_from_interferences () Real)
(declare-fun gate_driver_board_included () Real)
(declare-fun ground_segmentation_accuracy () Real)
(declare-fun hv_connection_realized () Real)
(declare-fun increase_detectability_of_critical_mechanical_faults () Real)
(declare-fun increase_detectability_of_electrical_faults () Real)
(declare-fun inference_time () Real)
(declare-fun interface_throughput () Real)
(declare-fun inverter_ac_output_connected () Real)
(declare-fun inverter_fault_detection_time () Real)
(declare-fun inverter_voltage_supply () Real)
(declare-fun kWh () Real)
(declare-fun longitudinal_displacement_error () Real)
(declare-fun max_distance () Real)
(declare-fun mcu_ensures_communication () Real)
(declare-fun mcu_ensures_internal_data_integrity () Real)
(declare-fun mcu_ensures_reliable_processing () Real)
(declare-fun mcu_provides_temperature_supervision () Real)
(declare-fun mcu_provides_timing_supervision () Real)
(declare-fun mcu_provides_voltage_supervision () Real)
(declare-fun mechanical_sensor_available () Real)
(declare-fun memory () Real)
(declare-fun microcontroller_used () Real)
(declare-fun motor_fault_detection_time () Real)
(declare-fun network_connection_frequency () Real)
(declare-fun occupancy_grid_accuracy () Real)
(declare-fun occupancy_grid_output () Real)
(declare-fun operating_temperature () Real)
(declare-fun operating_voltage () Real)
(declare-fun path_tracking_module_achieves_maximum_tracking_error () Real)
(declare-fun path_tracking_module_provides_steering_command_deviation () Real)
(declare-fun pmic_detects_anomalies_in_board () Real)
(declare-fun pmic_detects_anomalies_in_device () Real)
(declare-fun pmic_detects_anomalies_in_user_ic () Real)
(declare-fun power_consumption () Real)
(declare-fun power_inverter_cooled_by_liquid_cooling_system () Real)
(declare-fun power_loss () Real)
(declare-fun power_supply_system () Real)
(declare-fun powertrain_fulfills_hv_safety_requirements () Real)
(declare-fun ppu_executes_nn () Real)
(declare-fun pressure_provided_by_vehicle () Real)
(declare-fun requests_per_minute () Real)
(declare-fun risk_of_unseen_objects () Real)
(declare-fun rotor_position_measured () Real)
(declare-fun safety_time_range () Real)
(declare-fun scalability () Real)
(declare-fun semantic_occupancy_grid_miou () Real)
(declare-fun semantic_point_cloud_miou () Real)
(declare-fun sensor_overlap () Real)
(declare-fun sensor_placement_sufficient_features () Real)
(declare-fun short_circuit_detection_time () Real)
(declare-fun single_fault_inverter () Real)
(declare-fun single_fault_motor () Real)
(declare-fun specified_amount () Real)
(declare-fun speed () Real)
(declare-fun sufficient_data_sets_provided () Real)
(declare-fun sw_supports_matlab_simulink () Real)
(declare-fun sw_supports_ml_framework () Real)
(declare-fun temperature_internal_components_measured () Real)
(declare-fun temperature_provided_to_microcontroller () Real)
(declare-fun traffic_simulation () Real)
(declare-fun transistor_voltage () Real)
(declare-fun vehicle_launch_time () Real)
(declare-fun virtual_testcase_semantics_translateable () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(declare-fun hv_voltage_sensor () Real)
(declare-fun current_sensor () Real)
(assert (= hv_voltage_sensor current_sensor))
(declare-fun temperature_sensor () Real)
(declare-fun temperature_internal_components () Real)
(assert (= temperature_sensor temperature_internal_components))
(declare-fun rotor_position_sensor () Real)
(assert (= rotor_position_sensor rotor_position_measured))
(declare-fun phase_output_voltage () Real)
(declare-fun common_mode_voltage () Real)
(assert (= phase_output_voltage common_mode_voltage))
(declare-fun phase_to_phase_voltage () Real)
(assert (= phase_to_phase_voltage common_mode_voltage))
(declare-fun gate_voltage () Real)
(declare-fun drain_source_voltage () Real)
(assert (= gate_voltage drain_source_voltage))
(declare-fun motor_voltage () Real)
(assert (= motor_voltage drain_source_voltage))
(declare-fun bearing_currents () Real)
(declare-fun ac_phase_currents () Real)
(assert (= bearing_currents ac_phase_currents))
(declare-fun motor_current () Real)
(assert (= motor_current ac_phase_currents))
(declare-fun phase_current () Real)
(assert (= phase_current ac_phase_currents))
(declare-fun phase_currents () Real)
(assert (= phase_currents ac_phase_currents))
(declare-fun temperatures () Real)
(declare-fun temperature () Real)
(assert (= temperatures temperature))
(declare-fun continuous_torque () Real)
(declare-fun continuous_power () Real)
(assert (= continuous_torque continuous_power))
(declare-fun maximum_motor_power () Real)
(assert (= maximum_motor_power continuous_power))
(declare-fun powertrain_max_power () Real)
(assert (= powertrain_max_power continuous_power))
(declare-fun powertrain_max_torque () Real)
(assert (= powertrain_max_torque continuous_power))
(declare-fun powertrain_output_power () Real)
(assert (= powertrain_output_power continuous_power))
(declare-fun powertrain_output_torque () Real)
(assert (= powertrain_output_torque continuous_power))
(declare-fun rotor_speed () Real)
(declare-fun motor_speed () Real)
(assert (= rotor_speed motor_speed))
(assert (= motor_fault_detection_time inverter_fault_detection_time))
(assert (= short_circuit_detection_time inverter_fault_detection_time))
(declare-fun detectability_of_electrical_faults () Real)
(declare-fun detectability_of_critical_mechanical_faults () Real)
(assert (= detectability_of_electrical_faults detectability_of_critical_mechanical_faults))
(declare-fun torque_fluctuations () Real)
(declare-fun torque_accuracy () Real)
(assert (= torque_fluctuations torque_accuracy))
(declare-fun maximum_current () Real)
(declare-fun battery_current () Real)
(assert (= maximum_current battery_current))
(declare-fun measured_battery_current () Real)
(assert (= measured_battery_current battery_current))
(declare-fun cell_voltages () Real)
(declare-fun cell_voltage () Real)
(assert (= cell_voltages cell_voltage))
(declare-fun temperature_sensor_drift () Real)
(declare-fun temperature_sensor_anomaly_detected () Real)
(assert (= temperature_sensor_drift temperature_sensor_anomaly_detected))
(declare-fun temperature_sensor_drift_detected () Real)
(assert (= temperature_sensor_drift_detected temperature_sensor_anomaly_detected))
(declare-fun temperature_sensor_interface_degradation () Real)
(assert (= temperature_sensor_interface_degradation temperature_sensor_anomaly_detected))
(declare-fun temperature_sensor_interface_degradation_detected () Real)
(assert (= temperature_sensor_interface_degradation_detected temperature_sensor_anomaly_detected))
(declare-fun anomalies_in_device () Real)
(declare-fun anomalies_in_board () Real)
(assert (= anomalies_in_device anomalies_in_board))
(declare-fun anomalies_in_user_ic () Real)
(assert (= anomalies_in_user_ic anomalies_in_board))
(declare-fun temperature_change () Real)
(declare-fun relative_humidity () Real)
(assert (= temperature_change relative_humidity))
(declare-fun adas_ad_function_behavior () Real)
(declare-fun adas_ad_function_availability () Real)
(assert (= adas_ad_function_behavior adas_ad_function_availability))
(declare-fun adas_ad_function_integrateability () Real)
(assert (= adas_ad_function_integrateability adas_ad_function_availability))
(declare-fun adas_ad_function_signals_accessible () Real)
(assert (= adas_ad_function_signals_accessible adas_ad_function_availability))
(assert (= ego_vehicle_signals_accessible adas_ad_function_availability))
(declare-fun human_driver_behavior () Real)
(assert (= human_driver_behavior adas_ad_function_availability))
(declare-fun deviation_detection () Real)
(assert (= deviation_detection_real_time deviation_detection))
(assert (= deviation_detection_simulation deviation_detection))
(declare-fun critical_scenarios () Real)
(declare-fun critical_scenario_generation () Real)
(assert (= critical_scenarios critical_scenario_generation))
(declare-fun crosswalk_handling () Real)
(declare-fun crosswalk_detection () Real)
(assert (= crosswalk_handling crosswalk_detection))
(declare-fun decision_making_module_provides_decision_for_fetch_up_of_customer_from_defined_zone () Real)
(declare-fun decision_making_module_provides_abstract_longitudinal_and_road_based_lateral_decisions () Real)
(assert (= decision_making_module_provides_decision_for_fetch_up_of_customer_from_defined_zone decision_making_module_provides_abstract_longitudinal_and_road_based_lateral_decisions))
(declare-fun decision_making_module_provides_decision_for_safe_overtaking_of_slower_traffic_participants () Real)
(assert (= decision_making_module_provides_decision_for_safe_overtaking_of_slower_traffic_participants decision_making_module_provides_abstract_longitudinal_and_road_based_lateral_decisions))
(declare-fun path_planning_module_provides_reference_paths_with_limited_curvature () Real)
(declare-fun path_planning_module_provides_continuous_reference_path_representation () Real)
(assert (= path_planning_module_provides_reference_paths_with_limited_curvature path_planning_module_provides_continuous_reference_path_representation))
(assert (= path_tracking_module_provides_steering_command_deviation path_tracking_module_achieves_maximum_tracking_error))
(declare-fun path_tracking_module_translates_reference_path_into_steering_commands () Real)
(assert (= path_tracking_module_translates_reference_path_into_steering_commands path_tracking_module_achieves_maximum_tracking_error))
(assert (= occupancy_grid_output occupancy_grid_accuracy))
(assert (= semantic_point_cloud_miou semantic_occupancy_grid_miou))
(declare-fun time_optimized_route_time () Real)
(declare-fun energy_optimized_route_time () Real)
(assert (= time_optimized_route_time energy_optimized_route_time))
(declare-fun charging_status () Real)
(declare-fun charging_power () Real)
(assert (= charging_status charging_power))
(declare-fun state_of_charge () Real)
(assert (= state_of_charge charging_power))
(declare-fun power_inverter_voltage_supply () Real)
(assert (= power_inverter_voltage_supply inverter_voltage_supply))
(assert (= power_supply_system inverter_voltage_supply))
(declare-fun can () Real)
(assert (= can_communication_interfaces can))
(assert (= communication_interfaces can))
(assert (= gate_driver_board_included control_board_included))
(declare-fun dc_link_voltage () Real)
(assert (= dc_voltage_measured dc_link_voltage))
(declare-fun reliable_processing () Real)
(declare-fun communication () Real)
(assert (= reliable_processing communication))
(declare-fun voltage_waveform () Real)
(declare-fun current_waveform () Real)
(assert (= voltage_waveform current_waveform))
(declare-fun iso26262_compliance () Real)
(declare-fun aec_q100_compliance () Real)
(assert (= iso26262_compliance aec_q100_compliance))
(declare-fun data_transfer_rate () Real)
(declare-fun data_transfer () Real)
(assert (= data_transfer_rate data_transfer))
(declare-fun external_data_sources () Real)
(assert (= external_data_sources data_transfer))
(declare-fun measured_motor_data_frequency () Real)
(declare-fun diagnostic_system_input_frequency () Real)
(assert (= measured_motor_data_frequency diagnostic_system_input_frequency))
(declare-fun voltage_rating () Real)
(assert (= voltage_rating transistor_voltage))

; ===== Document: AI =====
; id=f99b0687-b847-41e3-b4cb-ea1382850752, name=AI4CSM_WP1_SCD4.1_2
(assert (! (> powertrain_fulfills_hv_safety_requirements 0.0) :named AI_AI4CSM_WP1_SCD4_1_2))
; id=3effb75f-8d0f-4b86-8210-105b6a8a3896, name=AI4CSM_WP1_SCD4.1_3
(assert (! (or (> single_fault_inverter 0.0) (<= single_fault_motor 50.0)) :named AI_AI4CSM_WP1_SCD4_1_3))
; id=0a498135-64f0-44c2-8d0a-ff35be63eb76, name=AI4CSM_WP1_SCD4.1_4
(assert (! (and (= transistor_voltage 650.0) (= TRANSISTOR_TYPE GAN_EMODE)) :named AI_AI4CSM_WP1_SCD4_1_4))
; id=3eff8ee0-44a8-4cf2-b9b1-e9c8c935a921, name=AI4CSM_WP1_SCD4.1_5
(assert (! (and (> rotor_position_measured 0.0) (= COMMUNICATION_INTERFACE DIGITAL)) :named AI_AI4CSM_WP1_SCD4_1_5))
; id=aef4c929-adde-45e2-aef2-0fe0e027f583, name=AI4CSM_WP1_SCD4.1_6
(assert (! (= MICROCONTROLLER_TYPE INFINEON_AURIX_3G_TC49X) :named AI_AI4CSM_WP1_SCD4_1_6))
; id=c5dbf6cb-df3b-4bb3-a9fd-fba79bdfa5b8, name=AI4CSM_WP1_SCD4.1_7
(assert (! (and (= SOFTWARE_FUNCTIONS_INCLUDE MULTIPHASE_MOTOR_CONTROL) (> DIAGNOSTICS 0.0)) :named AI_AI4CSM_WP1_SCD4_1_7))
; id=0d36cd83-85ca-4d3a-b2c6-5691115df51c, name=AI4CSM_WP1_SCD4.1_8
(assert (! (or (<= inverter_fault_detection_time 100.0) (<= inverter_fault_detection_time 50.0)) :named AI_AI4CSM_WP1_SCD4_1_8))
; id=9b6d2da7-e865-44df-a3a2-7484d92b864b, name=AI4CSM_WP1_SCD4.1_9
(assert (! (<= motor_fault_detection_time 30.0) :named AI_AI4CSM_WP1_SCD4_1_9))
; id=2276f93f-eeda-4972-adaf-51471b218328, name=AI4CSM_WP1_SCD4.1_11
(assert (! (and (> increase_detectability_of_electrical_faults 0.0) (> increase_detectability_of_critical_mechanical_faults 0.0)) :named AI_AI4CSM_WP1_SCD4_1_11))
; id=e9dc742a-d6d8-472a-a674-994294758c2c, name=AI4CSM_WP1_SCD4.1_12
(assert (! (> algorithm_power_efficiency classical_foc_control_algorithm) :named AI_AI4CSM_WP1_SCD4_1_12))
; id=05564d0f-510b-48c6-91ba-cc3352172c28, name=AI4CSM_WP1_SCD4.2_5
(assert (! (> ppu_executes_nn 0.0) :named AI_AI4CSM_WP1_SCD4_2_5))
; id=8691c5a0-48b4-477d-a678-137dcd3a65bf, name=AI4CSM_WP1_SCD4.2_6
(assert (! (> sw_supports_ml_framework 0.0) :named AI_AI4CSM_WP1_SCD4_2_6))
; id=a33377b0-1ce8-423d-b0d7-0425d31899bf, name=AI4CSM_WP1_SCD4.2_7
(assert (! (> sw_supports_matlab_simulink 0.0) :named AI_AI4CSM_WP1_SCD4_2_7))
; id=c7cf2af9-38cd-47ac-97fd-df45e2c87964, name=AI4CSM_WP1_SCD4.4_2
(assert (! (or (> pmic_detects_anomalies_in_device 0.0) (> pmic_detects_anomalies_in_board 0.0)) :named AI_AI4CSM_WP1_SCD4_4_2))
; id=aebca26e-51c1-4ab3-ae67-6e97601dc1ac, name=AI4CSM_WP1_SCD4.6_2
(assert (! (> detection_accuracy 90.0) :named AI_AI4CSM_WP1_SCD4_6_2))
; id=391562c3-21f7-423c-bf40-e24d799023d3, name=AI4CSM_WP1_SCD2.1_26
(assert (! (= energy_consumption kWh) :named AI_AI4CSM_WP1_SCD2_1_26))
; id=8d4a1162-a381-45d1-b7c3-95bf3832c8b2, name=AI4CSM_WP1_SCD1.1_2
(assert (! (= ADAS_AD_function_availability SIMILAR_TO_SIMULATION) :named AI_AI4CSM_WP1_SCD1_1_2))
; id=372c6eaa-d72e-4480-8343-5a4c42d3973a, name=AI4CSM_WP1_SCD1.1_3
(assert (! (> ADAS_AD_function_integrateability 0.0) :named AI_AI4CSM_WP1_SCD1_1_3))
; id=6aca68ed-b20d-4251-a1fd-9704a1e21cfe, name=AI4CSM_WP1_SCD1.1_4
(assert (! (and (> ego_vehicle_signals_accessible 0.0) (> ADAS_AD_function_signals_accessible 0.0)) :named AI_AI4CSM_WP1_SCD1_1_4))
; id=f4ecae4b-4660-43ab-b1e3-d29bfaf7e177, name=AI4CSM_WP1_SCD1.1.5
(assert (! (and (> demonstrator_vehicle_signals_accessible 0.0) (> ADAS_AD_function_signals_accessible 0.0)) :named AI_AI4CSM_WP1_SCD1_1_5))
; id=e3474f7d-332f-429b-b28a-139291b156a8, name=AI4CSM_WP1_SCD1.1.6
(assert (! (> deviation_detection_simulation 0.0) :named AI_AI4CSM_WP1_SCD1_1_6))
; id=7e2be22c-c668-4faa-a561-9ee820744438, name=AI4CSM_WP1_SCD1.1.7
(assert (! (> deviation_detection_real_time 0.0) :named AI_AI4CSM_WP1_SCD1_1_7))
; id=839739c9-6cac-4959-a54f-3b1569493319, name=AI4CSM_WP1_SCD1.1.8
(assert (! (> data_buffer_implemented 0.0) :named AI_AI4CSM_WP1_SCD1_1_8))
; id=15daac52-ad6d-4701-9b01-ac0ab4d1d922, name=AI4CSM_WP1_SCD1.1.9
(assert (! (or (= data_conversion_format OSI) (= data_conversion_format OpenScenario)) :named AI_AI4CSM_WP1_SCD1_1_9))
; id=2f31b352-c3be-4c6b-80c1-8171ec3a23e0, name=AI4CSM_WP1_SCD1.1.10
(assert (! (> virtual_testcase_semantics_translateable 0.0) :named AI_AI4CSM_WP1_SCD1_1_10))
; id=6f66f03f-8ab2-4438-a886-4d0de7d55889, name=AI4CSM_WP1_SCD1.1.11
(assert (! (> critical_virtual_testcase_parameters_identified 0.0) :named AI_AI4CSM_WP1_SCD1_1_11))
; id=83ec89bb-21f2-4155-b76b-575be788fcf7, name=AI4CSM_WP1_SCD1.2_11
(assert (! (< path_tracking_module_achieves_maximum_tracking_error 0.4) :named AI_AI4CSM_WP1_SCD1_2_11))
; id=a6467f56-78b7-4368-aacf-c3a8ede7ce4e, name=AI4CSM_WP1_SCD1.2_12
(assert (! (< path_tracking_module_provides_steering_command_deviation 0.3) :named AI_AI4CSM_WP1_SCD1_2_12))
; id=e7a13a29-43ac-4ce7-9e39-d53fafc84f28, name=AI4CSM_WP1_SCD1.2_14
(assert (! (<= longitudinal_displacement_error MAX_ERROR) :named AI_AI4CSM_WP1_SCD1_2_14))
; id=6827d461-a2f1-4168-9528-3fbccf94b5a9, name=AI4CSM_WP1_SCD1.2_15
(assert (! (<= vehicle_launch_time REASONABLE_TIME) :named AI_AI4CSM_WP1_SCD1_2_15))
; id=a2cfe2b4-d729-4d66-974c-71af61a6513b, name=AI4CSM_WP1_SCD1.2_16
(assert (! (> safety_time_range 0.0) :named AI_AI4CSM_WP1_SCD1_2_16))
; id=8ec35083-75a4-4807-83d0-c9b00b657302, name=AI4CSM_WP1_SCD1.2_17
(assert (! (or (= occupancy_grid_output OCCUPIED) (= occupancy_grid_output FREE)) :named AI_AI4CSM_WP1_SCD1_2_17))
; id=802d20e4-78dd-4609-a8f8-c60395928e1c, name=AI4CSM_WP1_SCD1.2_20
(assert (! (> occupancy_grid_accuracy 80.0) :named AI_AI4CSM_WP1_SCD1_2_20))
; id=aa264749-9923-4328-9098-e5788727180b, name=AI4CSM_WP1_SCD1.2_21
(assert (! (>= ground_segmentation_accuracy MIN_ACCURACY) :named AI_AI4CSM_WP1_SCD1_2_21))
; id=c0576693-165f-4a6c-85ab-c8a387fc2230, name=AI4CSM_WP1_SCD1.2_22
(assert (! (>= semantic_point_cloud_miou MIN_MIOU) :named AI_AI4CSM_WP1_SCD1_2_22))
; id=7c117c16-ac4b-40e5-8bca-742c06d5a33d, name=AI4CSM_WP1_SCD1.2_23
(assert (! (>= semantic_occupancy_grid_miou MIN_MIOU) :named AI_AI4CSM_WP1_SCD1_2_23))
; id=e57215ef-2038-4319-9246-e6980148148f, name=AI4CSM_WP1_SCD1.2_26
(assert (! (> freedom_from_interferences 0.0) :named AI_AI4CSM_WP1_SCD1_2_26))
; id=67808277-907c-4049-b439-bfa076271a1b, name=AI4CSM_WP1_SCD1.3_6
(assert (! (<= max_distance 40.0) :named AI_AI4CSM_WP1_SCD1_3_6))
; id=ed8b27ae-3d91-4d38-8cfb-ac018afc5b82, name=AI4CSM_WP1_SCD1.3_7
(assert (! (>= memory specified_amount) :named AI_AI4CSM_WP1_SCD1_3_7))
; id=d2b9e58a-abea-4201-b6ed-8d5d200808e6, name=AI4CSM_WP1_SCD1.3_8
(assert (! (>= bandwidth defined_bandwidth) :named AI_AI4CSM_WP1_SCD1_3_8))
; id=5352d8bd-893a-4ba9-8def-178d8294e4e9, name=AI4CSM_WP1_SCD1.3_9
(assert (! (>= requests_per_minute defined_time_frame) :named AI_AI4CSM_WP1_SCD1_3_9))
; id=1df3d486-0ffd-4590-83d0-10cf34c0be64, name=AI4CSM_WP1_SCD1.3_10
(assert (! (>= scalability defined_number_of_users) :named AI_AI4CSM_WP1_SCD1_3_10))
; id=1134da50-ae0f-4ff7-ba17-2a48ee8ab972, name=AI4CSM_WP1_SCD1.3_16
(assert (! (= traffic_simulation YES) :named AI_AI4CSM_WP1_SCD1_3_16))
; id=d021d760-4a10-4571-b4af-88d54e622034, name=AI4CSM_WP1_SCD1.3_17
(assert (! (= amberg_simulation YES) :named AI_AI4CSM_WP1_SCD1_3_17))
; id=63ce3dc1-e9a1-4480-8ebf-56b8d282579a, name=AI4CSM_WP_SCD2_1_27
(assert (! (> inverter_ac_output_connected 0.0) :named AI_AI4CSM_WP_SCD2_1_27))
; id=23698bf0-ad62-414d-b9db-9e18820fe7b7, name=AI4CSM_WP_SCD2_1_28
(assert (! (> hv_connection_realized 0.0) :named AI_AI4CSM_WP_SCD2_1_28))
; id=3bf0e316-1d44-4fc1-8d01-328314705fd5, name=AI4CSM_WP_SCD2_1_29
(assert (! (= inverter_voltage_supply 12.0) :named AI_AI4CSM_WP_SCD2_1_29))
; id=38e3ec78-5886-4369-b28b-f89f566544c3, name=AI4CSM_WP_SCD2_1_30
(assert (! (= can_communication_interfaces 2.0) :named AI_AI4CSM_WP_SCD2_1_30))
; id=eb847927-fbcf-4028-ad14-dbe55f946ed6, name=AI4CSM_WP1_SCD2_1_35
(assert (! (and (> ac_phase_currents_measured 0.0) (> ac_phase_currents_provided_to_microcontroller 0.0)) :named AI_AI4CSM_WP1_SCD2_1_35))
; id=c4d32ceb-3e67-43f6-af2f-3ebe65c680ab, name=AI4CSM_WP1_SCD2_1_36
(assert (! (and (> temperature_internal_components_measured 0.0) (> temperature_provided_to_microcontroller 0.0)) :named AI_AI4CSM_WP1_SCD2_1_36))
; id=342022d6-6453-4abb-809b-866b69d8f9da, name=AI4CSM_WP1_SCD2_1_37
(assert (! (and (> power_inverter_cooled_by_liquid_cooling_system 0.0) (> coolant_provided_by_vehicle 0.0)) :named AI_AI4CSM_WP1_SCD2_1_37))
; id=f1c7d3e4-42dd-40a9-b188-adc33b3f44cd, name=AI4CSM_WP_SCD2_1_44
(assert (! (and (> mcu_ensures_reliable_processing 0.0) (> mcu_ensures_internal_data_integrity 0.0)) :named AI_AI4CSM_WP_SCD2_1_44))
; id=6b6db295-0261-4b7f-9609-68887c8e3772, name=AI4CSM_WP_SCD2_1_45
(assert (! (and (> mcu_provides_voltage_supervision 0.0) (> mcu_provides_temperature_supervision 0.0)) :named AI_AI4CSM_WP_SCD2_1_45))
; id=19ab2e98-a789-4769-8759-b956da0a6b56, name=AI4CSM_WP1_SCD2_1_48
(assert (! (and (< short_circuit_detection_time 30.0) (>= speed 20.0)) :named AI_AI4CSM_WP1_SCD2_1_48))
; id=9e31aa25-c1dd-49d2-bca9-3c06279348f4, name=AI4CSM_WP1_SCD2_1_50
(assert (! (> dedicated_microcontroller_core 0.0) :named AI_AI4CSM_WP1_SCD2_1_50))
; id=700f113f-c738-4933-be65-8a64e3048f5b, name=AI4CSM_WP1_SCD2_1_51
(assert (! (< inference_time 5.0) :named AI_AI4CSM_WP1_SCD2_1_51))
; id=cb1cab32-91c0-41bf-a7fb-56de10984138, name=AI4CSM_WP1_SCD2_1_52
(assert (! (> mechanical_sensor_available 0.0) :named AI_AI4CSM_WP1_SCD2_1_52))
; id=11d3fccd-a42e-404e-808e-95f41f66f186, name=AI4CSM_WP1_SCD2_1_53
(assert (! (> sensor_placement_sufficient_features 0.0) :named AI_AI4CSM_WP1_SCD2_1_53))
; id=39d71515-4492-4a6e-9a47-ed272b373d0c, name=AI4CSM_WP1_SCD2_1_2
(assert (! (= risk_of_unseen_objects MINIMIZED) :named AI_AI4CSM_WP1_SCD2_1_2))
; id=7ea9d980-376e-4ea5-9487-5552d2bcd03b, name=AI4CSM_WP1_SCD2_1_3
(assert (! (> sensor_overlap 50.0) :named AI_AI4CSM_WP1_SCD2_1_3))
; id=42403ecc-d984-48e7-9ee9-b8cbedccb977, name=AI4CSM_WP_SCD2_1_4
(assert (! (< power_consumption 150.0) :named AI_AI4CSM_WP_SCD2_1_4))
; id=0fe80499-6f12-4189-8359-d851c2bbd41c, name=AI4CSM_WP_SCD2_1_5
(assert (! (> display_size 10.0) :named AI_AI4CSM_WP_SCD2_1_5))
; id=0686f2fe-f172-484d-8049-c667b4f552a8, name=AI4CSM_WP_SCD2_1_6
(assert (! (>= interface_throughput 1.0) :named AI_AI4CSM_WP_SCD2_1_6))
; id=46d01b88-dd70-4234-8867-77b10fcf2140, name=AI4CSM_WP_SCD2_1_7
(assert (! (= power_supply_system DEPLOYED) :named AI_AI4CSM_WP_SCD2_1_7))
; id=fa578e38-81ed-46a8-984a-ff8016c62728, name=AI4CSM_WP1_SCD2_1_21
(assert (! (and (>= operating_voltage 9.0) (<= operating_voltage 16.0)) :named AI_AI4CSM_WP1_SCD2_1_21))
; id=e761fe94-ce7c-4d22-b0a3-341ef4143ac7, name=AI4CSM_WP1_SCD2_1_22
(assert (! (<= power_consumption 5.0) :named AI_AI4CSM_WP1_SCD2_1_22))
; id=a96abb64-7723-40d7-bde0-a7d4060b8bf4, name=AI4CSM_WP1_SCD2_1_23
(assert (! (= communication_interfaces MATCH_HARDWARE_SETUP) :named AI_AI4CSM_WP1_SCD2_1_23))
; id=2db42a2e-85fd-45fa-a607-74d37f39ad2a, name=AI4CSM_WP1_SCD2_1_24
(assert (! (and (>= operating_temperature (- 40.0)) (<= operating_temperature 85.0)) :named AI_AI4CSM_WP1_SCD2_1_24))
; id=16ababdc-cfd7-43b3-b31d-4fee961443a9, name=AI4CSM_WP1_SCD2_1_25
(assert (! (> application_compatible_with_sw_framework 0.0) :named AI_AI4CSM_WP1_SCD2_1_25))
; id=ce565c5a-4e97-485b-9e40-15eda75266c7, name=AI4CSM_WP1_SCD2_1_9
(assert (! (> external_data_sources_used 0.0) :named AI_AI4CSM_WP1_SCD2_1_9))
; id=54b2a08e-dbf3-4acb-9f67-dc5f38aec0d3, name=AI4CSM_WP1_SCD2_1_10
(assert (! (> sufficient_data_sets_provided 0.0) :named AI_AI4CSM_WP1_SCD2_1_10))
; id=6e0182b6-e844-427e-b558-7ec306a86d0b, name=AI4CSM_WP1_SCD2_1_11
(assert (! (< network_connection_frequency 24.0) :named AI_AI4CSM_WP1_SCD2_1_11))
; id=673e7805-1208-4b19-aadd-79b08c4e21c5, name=AI4CSM_WP1_SCD2_1_12
(assert (! (> data_privacy_preserved 0.0) :named AI_AI4CSM_WP1_SCD2_1_12))
; id=05647b55-cb60-4bb1-b993-e74cf09caa0c, name=AI4CSM_WP1_SCD2_1_13
(assert (! (and (> ai_model_takes_speed 0.0) (= ai_model_takes_elevation_profile TRUE)) :named AI_AI4CSM_WP1_SCD2_1_13))
; id=ca0df302-2403-4f8c-ac07-368961768253, name=AI4CSM_WP1_SCD2_1_14
(assert (! (> energy_predictions_fast 0.0) :named AI_AI4CSM_WP1_SCD2_1_14))
; id=9aa0db0b-4533-4b56-ab5d-d5fa846bff63, name=AI4CSM_WP1_SCD2_1_15
(assert (! (> energy_prediction_done_in_cloud 0.0) :named AI_AI4CSM_WP1_SCD2_1_15))
; id=aaf49c29-a296-49e0-bce4-0a173a86153c, name=AI4CSM_WP1_SCD2_1_16
(assert (! (> energy_consumption_model_accuracy_sufficient 0.0) :named AI_AI4CSM_WP1_SCD2_1_16))
; id=97c7a61d-374c-4fbc-924a-abb298b94d78, name=AI4CSM_WP1_SCD2_1_17
(assert (! (=> (> federated_learning_system 0.0) (> cope_with_asynchronous_training 0.0)) :named AI_AI4CSM_WP1_SCD2_1_17))
; id=1686e0de-ed07-46e1-9a3c-c6408b593df4, name=AI4CSM_WP1_SCD2_1_18
(assert (! (=> (> federated_learning_system 0.0) (> create_self_improving_generic_model 0.0)) :named AI_AI4CSM_WP1_SCD2_1_18))
; id=0562160d-5ace-4fc8-b409-1b718b7cdd25, name=AI4CSM_WP1_SCD2_1_19
(assert (! (=> (> ai_edge_platform 0.0) (> enough_computing_power 0.0)) :named AI_AI4CSM_WP1_SCD2_1_19))
; id=8f413ec4-e4cf-451d-90f9-231b930b9222, name=AI4CSM_WP1_SCD2_1_20
(assert (! (=> (> explainable_ai_methods 0.0) (> applied_to_ai_model 0.0)) :named AI_AI4CSM_WP1_SCD2_1_20))

; ===== Document: A =====
; id=a19b92c7-e2be-45fa-ab07-8a30618162e4, name=A14CSM_WP_SCD1.1_12
(assert (! (> common_data_format_agreed 0.0) :named A_A14CSM_WP_SCD1_1_12))
; id=af9deb65-6143-4bf4-bde2-bfaa6777bb06, name=A14CSM_WP_SCD1.1_13
(assert (! (> expected_values_available 0.0) :named A_A14CSM_WP_SCD1_1_13))

; ===== Document: AL =====
; id=0b1d319c-6997-455d-8d65-e53c1b234619, name=AL4CSM_WP1_SCD2_1_31
(assert (! (> control_board_included 0.0) :named AL_AL4CSM_WP1_SCD2_1_31))
; id=2ade7143-2c6d-47a7-8959-bfc41c8296f2, name=AL4CSM_WP1_SCD2_1_32
(assert (! microcontroller_used :named AL_AL4CSM_WP1_SCD2_1_32))
; id=48f75cb3-db29-48c3-a586-ec84198d6b14, name=AL4CSM_WP1_SCD2_1_33
(assert (! (> gate_driver_board_included 0.0) :named AL_AL4CSM_WP1_SCD2_1_33))
; id=063f7c33-479d-4ca6-9370-876b389d2882, name=AL4CSM_WP1_SCD2_1_34
(assert (! (> dc_voltage_measured 0.0) :named AL_AL4CSM_WP1_SCD2_1_34))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
