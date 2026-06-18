; Auto-generated SMT-LIB2 from requirement BNF
(set-logic QF_NRA)
(set-option :produce-models true)
(set-option :produce-unsat-cores true)
(declare-fun OPERATING_MODE () Enum)
(declare-fun acceleration () Real)
(declare-fun axle_distance () Real)
(declare-fun battery_current () Real)
(declare-fun battery_voltage () Real)
(declare-fun brake_distance () Real)
(declare-fun bus_current () Real)
(declare-fun bus_speed () Real)
(declare-fun bus_voltage () Real)
(declare-fun camera_resolution () Real)
(declare-fun can_bitrate () Real)
(declare-fun cargo_capacity () Real)
(declare-fun control_rate () Real)
(declare-fun cpu_utilization () Real)
(declare-fun crank_torque () Real)
(declare-fun curb_to_curb_radius () Real)
(declare-fun curb_weight () Real)
(declare-fun detection_confidence () Real)
(declare-fun download_throughput () Real)
(declare-fun ecu_boot_time () Real)
(declare-fun engine_power () Real)
(declare-fun engine_torque () Real)
(declare-fun frame_drop_rate () Real)
(declare-fun frame_rate () Real)
(declare-fun fuel_tank_capacity () Real)
(declare-fun ground_clearance () Real)
(declare-fun ground_speed () Real)
(declare-fun image_size () Real)
(declare-fun inflation_pressure () Real)
(declare-fun latency () Real)
(declare-fun link_delay () Real)
(declare-fun log_storage () Real)
(declare-fun longitudinal_accel () Real)
(declare-fun map_staleness () Real)
(declare-fun map_update_age () Real)
(declare-fun memory_usage () Real)
(declare-fun network_latency () Real)
(declare-fun object_detection_confidence () Real)
(declare-fun ota_download_speed () Real)
(declare-fun output_power () Real)
(declare-fun packet_loss () Real)
(declare-fun processor_load () Real)
(declare-fun ram_usage () Real)
(declare-fun render_rate () Real)
(declare-fun response_time () Real)
(declare-fun ride_height () Real)
(declare-fun sample_frequency () Real)
(declare-fun sensor_sampling_rate () Real)
(declare-fun soc () Real)
(declare-fun startup_latency () Real)
(declare-fun state_of_charge () Real)
(declare-fun stopping_distance () Real)
(declare-fun tank_volume () Real)
(declare-fun telemetry_storage () Real)
(declare-fun tire_pressure () Real)
(declare-fun trunk_volume () Real)
(declare-fun turning_radius () Real)
(declare-fun update_frequency () Real)
(declare-fun vehicle_mass () Real)
(declare-fun vehicle_speed () Real)
(declare-fun wheelbase () Real)
(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))
(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))
(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))

; Ontology equalities (from 05_ontologies.json)
(assert (= vehicle_speed ground_speed))
(assert (= longitudinal_accel acceleration))
(assert (= stopping_distance brake_distance))
(assert (= turning_radius curb_to_curb_radius))
(assert (= tire_pressure inflation_pressure))
(assert (= engine_torque crank_torque))
(assert (= output_power engine_power))
(assert (= tank_volume fuel_tank_capacity))
(assert (= battery_voltage battery_current))
(assert (= bus_current battery_current))
(assert (= bus_voltage battery_current))
(assert (= state_of_charge soc))
(assert (= sensor_sampling_rate sample_frequency))
(assert (= ram_usage memory_usage))
(assert (= network_latency latency))
(assert (= startup_latency latency))
(assert (= frame_rate frame_drop_rate))
(assert (= render_rate frame_drop_rate))
(assert (= object_detection_confidence detection_confidence))
(assert (= map_update_age map_staleness))

; ===== Document: MRS =====
; id=16536631-18f6-4517-8a05-d712fd7c5ad6, name=MRS-002
(assert (! (<= acceleration 3.5) :named MRS_MRS_002))
; id=3e0e14dc-fd7a-43ef-889e-2d57d641dcaa, name=MRS-003
(assert (! (<= stopping_distance 40.0) :named MRS_MRS_003))
; id=ceba2238-7ed2-45ed-9eb8-a88b73662bc2, name=MRS-004
(assert (! (<= turning_radius 5.5) :named MRS_MRS_004))
; id=0bc6f798-31c5-4e63-ab03-6159bef330cc, name=MRS-005
(assert (! (<= tire_pressure 240.0) :named MRS_MRS_005))
; id=2cc820bf-77f8-4af6-b818-67b468dc3344, name=MRS-006
(assert (! (<= vehicle_mass 1600.0) :named MRS_MRS_006))
; id=0184ac1b-dc89-44cd-96c6-33f29beab70d, name=MRS-007
(assert (! (<= wheelbase 2700.0) :named MRS_MRS_007))
; id=63c7200f-0dba-49fc-84cf-946ec1ec6a95, name=MRS-008
(assert (! (<= ground_clearance 140.0) :named MRS_MRS_008))
; id=31d206e7-c7a1-4f49-9fb9-35ef3e8ce59b, name=MRS-009
(assert (! (<= trunk_volume 450.0) :named MRS_MRS_009))
; id=f893f5a0-4b69-4ca6-a44d-a46c5345ef59, name=MRS-010
(assert (! (<= engine_torque 320.0) :named MRS_MRS_010))
; id=3ef89a79-d4f6-41ab-aa80-9882baaff200, name=MRS-011
(assert (! (<= engine_power 150.0) :named MRS_MRS_011))
; id=36f9acc2-cced-420a-b8b4-39e605185544, name=MRS-012
(assert (! (<= fuel_tank_capacity 55.0) :named MRS_MRS_012))
; id=f0081abd-f969-4648-a915-d5bd52bd1645, name=MRS-013
(assert (! (<= battery_voltage 400.0) :named MRS_MRS_013))
; id=cca735be-a7cb-418e-b4ba-255e50fbc2d8, name=MRS-014
(assert (! (<= battery_current 300.0) :named MRS_MRS_014))
; id=cc680286-acbb-4c92-8886-7c94efe9edd6, name=MRS-015
(assert (! (<= state_of_charge 80.0) :named MRS_MRS_015))
; id=e2af0f3c-c2c8-42b3-8a02-60f2ecd985c7, name=MRS-016
(assert (! (<= sensor_sampling_rate 100.0) :named MRS_MRS_016))
; id=9c8239e3-855e-48fb-8121-fdaa4122ed79, name=MRS-017
(assert (! (<= can_bitrate 500.0) :named MRS_MRS_017))
; id=aa404ca4-c4f4-4b96-8e49-5889a07e1245, name=MRS-018
(assert (! (<= ecu_boot_time 800.0) :named MRS_MRS_018))
; id=c46950ef-c66b-41c9-b4e9-c1655a72fb0a, name=MRS-019
(assert (! (<= memory_usage 512.0) :named MRS_MRS_019))
; id=21943ba7-4a57-4156-954a-c639d4a00880, name=MRS-020
(assert (! (<= cpu_utilization 75.0) :named MRS_MRS_020))
; id=4465b528-6cc6-4f96-b2c3-cbdb4c29e9c6, name=MRS-021
(assert (! (<= response_time 50.0) :named MRS_MRS_021))
; id=61d0322e-0238-428e-932f-e36ec0f7b853, name=MRS-022
(assert (! (<= network_latency 20.0) :named MRS_MRS_022))
; id=865c53bc-f77a-4ed3-9fc9-f8c24dc8dc02, name=MRS-023
(assert (! (<= packet_loss 0.1) :named MRS_MRS_023))
; id=1ed27727-06aa-425a-a9ba-4c2ef3a6577a, name=MRS-024
(assert (! (<= camera_resolution 1920000.0) :named MRS_MRS_024))
; id=5fb91c20-eb2b-4ae0-a41b-51572442f6d4, name=MRS-025
(assert (! (<= frame_rate 60.0) :named MRS_MRS_025))
; id=8bac6c05-5e60-4767-8a6e-7d90f295c542, name=MRS-026
(assert (! (<= update_frequency 100.0) :named MRS_MRS_026))
; id=794d9353-e746-433e-82e4-462d9f4f0f95, name=MRS-027
(assert (! (<= object_detection_confidence 95.0) :named MRS_MRS_027))
; id=2ee039c7-bff3-4b1c-abef-046e7f27d377, name=MRS-028
(assert (! (<= map_update_age 7.0) :named MRS_MRS_028))
; id=717425b4-8806-4047-95dc-4a00882e2ec4, name=MRS-029
(assert (! (<= ota_download_speed 12.0) :named MRS_MRS_029))
; id=8780b277-fdd1-4d8d-b03b-7b1ddc2bb31b, name=MRS-030
(assert (! (<= log_storage 50.0) :named MRS_MRS_030))
; id=b4153864-957c-4947-bf90-07b1dcb15c8c, name=MRS-031
(assert (! (< vehicle_speed 153.0) :named MRS_MRS_031))
; id=c7405ee2-9ba1-4f2d-8977-555170bdf054, name=MRS-032
(assert (! (> acceleration 3.15) :named MRS_MRS_032))
; id=bfe01946-c157-4c2f-b4db-45e7a81194ef, name=MRS-033
(assert (! (<= stopping_distance 38.0) :named MRS_MRS_033))
; id=ee45fab9-3d0d-4a51-b80b-bd2cfb035847, name=MRS-034
(assert (! (<= turning_radius 6.0) :named MRS_MRS_034))
; id=000f0790-bab0-442b-be68-49720075f517, name=MRS-035
(assert (! (>= tire_pressure 252.0) :named MRS_MRS_035))
; id=a3e86d52-06a5-48d1-afd4-dde4a38f848c, name=MRS-036
(assert (! (< vehicle_mass 1760.0) :named MRS_MRS_036))
; id=8f952e17-473b-45c8-80f7-9206bc982e81, name=MRS-037
(assert (! (> wheelbase 3105.0) :named MRS_MRS_037))
; id=faf8c9c3-9f06-4244-b88a-fa9ad3b5e852, name=MRS-038
(assert (! (<= ground_clearance 119.0) :named MRS_MRS_038))
; id=1c721bb5-a1ff-48ce-85dd-c26e65711456, name=MRS-039
(assert (! (<= trunk_volume 405.0) :named MRS_MRS_039))
; id=71612f6c-a928-42e1-a98d-6a6406c12cc4, name=MRS-040
(assert (! (>= engine_torque 304.0) :named MRS_MRS_040))
; id=a45884c4-1fe0-4403-9a15-a1d8ce29a6df, name=MRS-041
(assert (! (< engine_power 150.0) :named MRS_MRS_041))
; id=6dd04183-904c-442f-b094-b24f08702007, name=MRS-042
(assert (! (> fuel_tank_capacity 58.0) :named MRS_MRS_042))
; id=cdd04395-8afb-4f64-98f0-2c8cdaf88808, name=MRS-043
(assert (! (<= battery_voltage 440.0) :named MRS_MRS_043))
; id=a7ecbe50-ab5e-4468-ab3c-472c585006aa, name=MRS-044
(assert (! (<= battery_current 345.0) :named MRS_MRS_044))
; id=bfd709ce-4577-452b-87a7-e8c1bfbad84b, name=MRS-045
(assert (! (>= state_of_charge 68.0) :named MRS_MRS_045))
; id=3dabc014-a797-44ef-b3d7-6fc5ce35e63d, name=MRS-046
(assert (! (< sensor_sampling_rate 90.0) :named MRS_MRS_046))
; id=1d1753dc-ca99-4ab0-ae9d-433f9d89aa6f, name=MRS-047
(assert (! (> can_bitrate 475.0) :named MRS_MRS_047))
; id=5f2fabc8-f4b6-4c47-9a6c-7d02a5a31f0b, name=MRS-048
(assert (! (<= ecu_boot_time 800.0) :named MRS_MRS_048))
; id=71af3ec9-b750-419e-bd61-39efb4020450, name=MRS-049
(assert (! (<= memory_usage 538.0) :named MRS_MRS_049))
; id=c7e812b1-5ae1-4879-ac2b-ab1dd1a450bb, name=MRS-050
(assert (! (>= cpu_utilization 82.5) :named MRS_MRS_050))
; id=17895f5a-c9e9-4dbc-9ed6-6506b3e8ffd9, name=MRS-051
(assert (! (< response_time 57.0) :named MRS_MRS_051))
; id=fc5f4b15-9e7e-4a7e-bdc4-de1618f0c945, name=MRS-052
(assert (! (> network_latency 17.0) :named MRS_MRS_052))
; id=15300407-db10-4424-8263-6c943fcebb24, name=MRS-053
(assert (! (<= packet_loss 0.09) :named MRS_MRS_053))
; id=fad05596-330d-41e0-a35c-64fc435d9541, name=MRS-054
(assert (! (<= camera_resolution 1824000.0) :named MRS_MRS_054))
; id=123b20a9-8b01-4871-8d93-101cf85f5433, name=MRS-055
(assert (! (>= frame_rate 60.0) :named MRS_MRS_055))
; id=13e9f58a-4c45-43a6-8627-16f8d967926e, name=MRS-056
(assert (! (< update_frequency 105.0) :named MRS_MRS_056))
; id=7b5bd393-9ebb-42ef-8e30-3e7f1ba3ebe3, name=MRS-057
(assert (! (> object_detection_confidence 104.5) :named MRS_MRS_057))
; id=c8f23225-0f54-4dd4-b65f-4d593f5d8fa8, name=MRS-058
(assert (! (<= map_update_age 8.0) :named MRS_MRS_058))
; id=1aeba22e-7459-4ade-a91d-dad3a91a8767, name=MRS-059
(assert (! (<= ota_download_speed 10.0) :named MRS_MRS_059))
; id=9a80962d-c5dd-4322-9321-c8c6bb01c1e8, name=MRS-060
(assert (! (>= log_storage 45.0) :named MRS_MRS_060))
; id=a20ae03b-954a-45e5-b552-b17aaf0ba5d1, name=MRS-061
(assert (! (< ground_speed 171.0) :named MRS_MRS_061))
; id=f16e0a52-194c-483c-a240-a7591990f898, name=MRS-062
(assert (! (> longitudinal_accel 3.5) :named MRS_MRS_062))
; id=ae0f0644-7cef-4c8a-ab7d-946766c9ae31, name=MRS-063
(assert (! (<= brake_distance 42.0) :named MRS_MRS_063))
; id=5195afae-0ebc-43d7-8070-6bcacca1a721, name=MRS-064
(assert (! (<= curb_to_curb_radius 6.0) :named MRS_MRS_064))
; id=b8442a90-68a1-46a3-af5d-50f3576f9c26, name=MRS-065
(assert (! (>= inflation_pressure 276.0) :named MRS_MRS_065))
; id=ed499d04-a3f0-4dde-8519-82eb707bee6e, name=MRS-066
(assert (! (< curb_weight 1360.0) :named MRS_MRS_066))
; id=5dbec179-98a4-4c25-8459-5a3783f8758d, name=MRS-067
(assert (! (> axle_distance 2430.0) :named MRS_MRS_067))
; id=fc84aa5b-2037-43e9-8089-9cec5703b4a3, name=MRS-068
(assert (! (<= ride_height 133.0) :named MRS_MRS_068))
; id=9ffa0c9f-e2dd-4f1b-9e76-6bfe0399b45f, name=MRS-069
(assert (! (<= cargo_capacity 450.0) :named MRS_MRS_069))
; id=f62d8c65-b145-4085-9145-38c71d8c064b, name=MRS-070
(assert (! (>= crank_torque 336.0) :named MRS_MRS_070))
; id=c1c3690f-8807-4833-964e-08fc77dee984, name=MRS-071
(assert (! (< output_power 165.0) :named MRS_MRS_071))
; id=206b6307-111c-4f85-8df8-c75e5d7a5ff2, name=MRS-072
(assert (! (> tank_volume 63.0) :named MRS_MRS_072))
; id=1b6125ee-d979-4ce9-bf3c-0f767a5a5e18, name=MRS-073
(assert (! (<= bus_voltage 340.0) :named MRS_MRS_073))
; id=4c3ba5db-121c-48f2-bc0e-0e30f5a13be4, name=MRS-074
(assert (! (<= bus_current 270.0) :named MRS_MRS_074))
; id=28590f9c-466f-408d-88af-df3eb5e0e46a, name=MRS-075
(assert (! (>= soc 76.0) :named MRS_MRS_075))
; id=d32d915f-9a59-4d40-8a6d-f9d0ce4b8e50, name=MRS-076
(assert (! (< sample_frequency 100.0) :named MRS_MRS_076))
; id=76a47bac-7b54-4ecd-84c2-8d5388a024ea, name=MRS-077
(assert (! (> bus_speed 525.0) :named MRS_MRS_077))
; id=79ba94e3-dd79-44df-809a-812baf38b0c9, name=MRS-078
(assert (! (<= startup_latency 880.0) :named MRS_MRS_078))
; id=a9b8083d-b4b5-41ea-ba3d-763a32c7d734, name=MRS-079
(assert (! (<= ram_usage 589.0) :named MRS_MRS_079))
; id=a8ba95b4-1f1a-40bc-bbab-e6e99b97423a, name=MRS-080
(assert (! (>= processor_load 63.75) :named MRS_MRS_080))
; id=b46a067e-4a08-42a8-96bc-587607b57f52, name=MRS-081
(assert (! (< latency 45.0) :named MRS_MRS_081))
; id=51a06040-476c-4971-ba07-7dc8513441c0, name=MRS-082
(assert (! (> link_delay 19.0) :named MRS_MRS_082))
; id=9cb8c77e-22db-4131-8801-57d3c4e99034, name=MRS-083
(assert (! (<= frame_drop_rate 0.1) :named MRS_MRS_083))
; id=521ab022-9d8d-44a6-817e-90b7bb6e7f5d, name=MRS-084
(assert (! (<= image_size 2016000.0) :named MRS_MRS_084))
; id=3b42de76-5c0f-4752-a83b-a25ddd7736aa, name=MRS-085
(assert (! (>= render_rate 66.0) :named MRS_MRS_085))
; id=178135ec-f163-4f04-a776-d88ce5c1a7db, name=MRS-086
(assert (! (< control_rate 115.0) :named MRS_MRS_086))
; id=4a0e853c-d7b0-4b7d-93c6-ff09c292f532, name=MRS-087
(assert (! (> detection_confidence 80.75) :named MRS_MRS_087))
; id=c15e37bc-73ec-4cec-b3d0-a8fe48f32b76, name=MRS-088
(assert (! (<= map_staleness 6.0) :named MRS_MRS_088))
; id=482ed7c7-617e-4c8a-91a4-9ffa69e4e2ea, name=MRS-089
(assert (! (<= download_throughput 11.0) :named MRS_MRS_089))
; id=e1df4c94-0e63-4727-82c1-2cde6b633a37, name=MRS-090
(assert (! (>= telemetry_storage 50.0) :named MRS_MRS_090))
; id=c10f7b7e-df23-4488-b1f3-d71e68ea9f84, name=MRS-091
(assert (! (< vehicle_speed 189.0) :named MRS_MRS_091))
; id=86a5afbe-2976-46e1-b79d-57ace00df50b, name=MRS-092
(assert (! (> acceleration 3.85) :named MRS_MRS_092))
; id=959ec406-f197-4efa-b2a3-ecaa077b23b9, name=MRS-093
(assert (! (<= stopping_distance 46.0) :named MRS_MRS_093))
; id=ee59907b-7c95-4ba5-aff6-51679dd009ac, name=MRS-094
(assert (! (<= turning_radius 5.0) :named MRS_MRS_094))
; id=687bb5b1-fda9-448e-99ec-7ccf36cdabfa, name=MRS-095
(assert (! (>= tire_pressure 216.0) :named MRS_MRS_095))
; id=33d353ca-ff1d-4967-9766-a5b08bda3d45, name=MRS-096
(assert (! (< vehicle_mass 1520.0) :named MRS_MRS_096))
; id=98462133-7595-4935-ba96-eed4adc571c6, name=MRS-097
(assert (! (> wheelbase 2700.0) :named MRS_MRS_097))
; id=2d462c1a-3e2a-41ee-b18c-a8337c3d2f35, name=MRS-098
(assert (! (<= ground_clearance 147.0) :named MRS_MRS_098))
; id=e82ad29d-137a-4643-a80b-500413415d49, name=MRS-099
(assert (! (<= trunk_volume 495.0) :named MRS_MRS_099))
; id=c63cbf15-1995-4d55-9d0e-6d1ab56f7c8e, name=MRS-100
(assert (! (>= engine_torque 368.0) :named MRS_MRS_100))

; ===== Document: ERS =====
; id=931d02b3-6159-4ac9-b83f-d9d26164fd9b, name=ERS-001
(assert (! (>= ground_speed 180.0) :named ERS_ERS_001))
; id=19951cbb-3077-4a10-a04d-58f684942557, name=ERS-002
(assert (! (>= longitudinal_accel 3.5) :named ERS_ERS_002))
; id=b36465ee-a053-44c9-864c-00023f258d47, name=ERS-003
(assert (! (>= brake_distance 40.0) :named ERS_ERS_003))
; id=b237f451-ad97-4877-8bfa-afee5422e612, name=ERS-004
(assert (! (>= curb_to_curb_radius 5.5) :named ERS_ERS_004))
; id=5677ca2e-9899-4b26-ab38-7658d292c71c, name=ERS-005
(assert (! (>= inflation_pressure 240.0) :named ERS_ERS_005))
; id=dd73ee78-5d56-49ec-a19c-818c13aebd45, name=ERS-006
(assert (! (>= curb_weight 1600.0) :named ERS_ERS_006))
; id=a26fed67-d18e-48f9-a00a-102cfa931e0b, name=ERS-007
(assert (! (>= axle_distance 2700.0) :named ERS_ERS_007))
; id=2ff58651-1ed5-4b58-b797-b8a2ed3008f7, name=ERS-008
(assert (! (>= ride_height 140.0) :named ERS_ERS_008))
; id=a07e1fbd-262b-4395-a1b5-45273809d318, name=ERS-009
(assert (! (>= cargo_capacity 450.0) :named ERS_ERS_009))
; id=39b70f3b-630b-4831-85d7-11ab2ec52642, name=ERS-010
(assert (! (>= crank_torque 320.0) :named ERS_ERS_010))
; id=e16ff383-c409-4632-a065-e30f4d76a5b6, name=ERS-011
(assert (! (>= output_power 150.0) :named ERS_ERS_011))
; id=06d9de87-514e-45ef-a17c-a1602a65edcb, name=ERS-012
(assert (! (>= tank_volume 55.0) :named ERS_ERS_012))
; id=b8224bcf-ca60-4d15-97da-1c823d4021c5, name=ERS-013
(assert (! (>= bus_voltage 400.0) :named ERS_ERS_013))
; id=a812d1d0-47a7-4439-8d49-bfcbbdf695ee, name=ERS-014
(assert (! (>= bus_current 300.0) :named ERS_ERS_014))
; id=c5fa784a-fa32-47c8-bd51-dcf5de262e40, name=ERS-015
(assert (! (>= soc 80.0) :named ERS_ERS_015))
; id=7cc43943-0bbe-4ea1-b272-9f394ffbb069, name=ERS-016
(assert (! (>= sample_frequency 100.0) :named ERS_ERS_016))
; id=36a56c83-3a0f-4eea-8165-6faf4b38f3ac, name=ERS-017
(assert (! (>= bus_speed 500.0) :named ERS_ERS_017))
; id=c428d15e-9b56-4d1d-80e7-576458692c97, name=ERS-018
(assert (! (>= startup_latency 800.0) :named ERS_ERS_018))
; id=bfdb7538-448a-447e-9814-0d4b3312a6d5, name=ERS-019
(assert (! (>= ram_usage 512.0) :named ERS_ERS_019))
; id=2ccdc171-cf74-4f20-abcf-abfdc00c2e29, name=ERS-020
(assert (! (>= processor_load 75.0) :named ERS_ERS_020))
; id=2a4ca63c-acc8-46aa-8fb8-1f37da65da9e, name=ERS-021
(assert (! (>= latency 50.0) :named ERS_ERS_021))
; id=8db37532-0eca-410b-87ed-f3a040ccc380, name=ERS-022
(assert (! (>= link_delay 20.0) :named ERS_ERS_022))
; id=469f155f-6300-409d-aac9-2aa2ae25c3ed, name=ERS-023
(assert (! (>= frame_drop_rate 0.1) :named ERS_ERS_023))
; id=b333a5dc-2dbe-4f16-b6da-ecf728a89894, name=ERS-024
(assert (! (>= image_size 1920000.0) :named ERS_ERS_024))
; id=a5773c02-68f4-4333-be60-777e66828fa7, name=ERS-025
(assert (! (>= render_rate 60.0) :named ERS_ERS_025))
; id=3211d004-61e1-4b3f-ad93-b1a06d0f951a, name=ERS-026
(assert (! (>= control_rate 100.0) :named ERS_ERS_026))
; id=20166209-03b0-4ef6-afac-6ce6802e0e54, name=ERS-027
(assert (! (>= detection_confidence 95.0) :named ERS_ERS_027))
; id=e82b3f78-ec46-42c5-af1c-d593aa63b6bc, name=ERS-028
(assert (! (>= map_staleness 7.0) :named ERS_ERS_028))
; id=3da511c6-7df4-4d13-95dc-052e237871ab, name=ERS-030
(assert (! (>= telemetry_storage 50.0) :named ERS_ERS_030))
; id=10031ece-657c-45b0-b4c0-6250010f6a2c, name=ERS-031
(assert (! (< vehicle_speed 153.0) :named ERS_ERS_031))
; id=f6c7ff05-2ebc-46a7-854c-175b13152b2e, name=ERS-032
(assert (! (> acceleration 3.15) :named ERS_ERS_032))
; id=a0116ac6-808d-4f6c-a3c7-2ac67c6f9c58, name=ERS-033
(assert (! (<= stopping_distance 38.0) :named ERS_ERS_033))
; id=801c8d9c-d601-4950-a077-c111a544c6d8, name=ERS-034
(assert (! (<= turning_radius 6.0) :named ERS_ERS_034))
; id=d8097282-f49e-4fe9-a5d3-7a264a649e1d, name=ERS-035
(assert (! (>= tire_pressure 252.0) :named ERS_ERS_035))
; id=d71fb3be-76e2-4b2c-8542-963ada5ef3e8, name=ERS-036
(assert (! (< vehicle_mass 1760.0) :named ERS_ERS_036))
; id=6c2fb1f4-3177-47e8-b135-95ecbad2c466, name=ERS-037
(assert (! (> wheelbase 3105.0) :named ERS_ERS_037))
; id=71e8e5e6-4b27-4ab6-b5bf-b74444079954, name=ERS-038
(assert (! (<= ground_clearance 119.0) :named ERS_ERS_038))
; id=cd11c971-3e82-4d7f-b35e-f11f87fdcc7b, name=ERS-039
(assert (! (<= trunk_volume 405.0) :named ERS_ERS_039))
; id=d4f231eb-8d69-4eb2-b8b1-be143b9a2420, name=ERS-040
(assert (! (>= engine_torque 304.0) :named ERS_ERS_040))
; id=ca2e0801-8fb7-4956-b0ab-bfddbf7fb753, name=ERS-041
(assert (! (< engine_power 150.0) :named ERS_ERS_041))
; id=ed752368-ceb1-4ab6-beaf-838e2d982d6d, name=ERS-042
(assert (! (> fuel_tank_capacity 58.0) :named ERS_ERS_042))
; id=73be0098-866c-4230-94e3-0b81c92663fc, name=ERS-043
(assert (! (<= battery_voltage 440.0) :named ERS_ERS_043))
; id=3dd8150a-fc78-4b23-86cc-8894cb5aab65, name=ERS-044
(assert (! (<= battery_current 345.0) :named ERS_ERS_044))
; id=fd1f9026-4203-4031-a36b-a05654fd4f6d, name=ERS-045
(assert (! (>= state_of_charge 68.0) :named ERS_ERS_045))
; id=91062f36-494f-4cfe-bd76-d68e871e1e6f, name=ERS-046
(assert (! (< sensor_sampling_rate 90.0) :named ERS_ERS_046))
; id=6d318685-6e54-4541-950f-a13082821520, name=ERS-047
(assert (! (> can_bitrate 475.0) :named ERS_ERS_047))
; id=b884e3aa-958d-476b-9c65-4581f82263f0, name=ERS-048
(assert (! (<= ecu_boot_time 800.0) :named ERS_ERS_048))
; id=f8f4ae9b-dd8c-4b8d-903d-1062ba07054a, name=ERS-049
(assert (! (<= memory_usage 538.0) :named ERS_ERS_049))
; id=26a0364f-e5c1-442b-9003-126739114c7d, name=ERS-050
(assert (! (>= cpu_utilization 82.5) :named ERS_ERS_050))
; id=97d19131-6c47-4dac-b175-ff0f264d63bb, name=ERS-051
(assert (! (< response_time 57.0) :named ERS_ERS_051))
; id=78efb3ed-46ab-49f6-9a08-8180557b33a6, name=ERS-052
(assert (! (> network_latency 17.0) :named ERS_ERS_052))
; id=919fa38f-8a82-4cda-ab90-f4b646152216, name=ERS-053
(assert (! (<= packet_loss 0.09) :named ERS_ERS_053))
; id=cedf765a-79f3-4c9c-b8fc-dc90fba9d003, name=ERS-054
(assert (! (<= camera_resolution 1824000.0) :named ERS_ERS_054))
; id=8511ed48-8070-4207-9d73-5b639bcd2ef3, name=ERS-055
(assert (! (>= frame_rate 60.0) :named ERS_ERS_055))
; id=031e70ae-4638-431b-bfd9-e8e3248f49b5, name=ERS-056
(assert (! (< update_frequency 105.0) :named ERS_ERS_056))
; id=9f89c230-b403-4e71-ad61-2948180c641b, name=ERS-057
(assert (! (> object_detection_confidence 104.5) :named ERS_ERS_057))
; id=457958ad-7a4d-4ab0-a30e-cd72b6a38ab1, name=ERS-058
(assert (! (<= map_update_age 8.0) :named ERS_ERS_058))
; id=e2a8f197-c8a7-431b-8ef4-4506ba13f057, name=ERS-059
(assert (! (<= ota_download_speed 10.0) :named ERS_ERS_059))
; id=4a6df9de-8fe2-452a-873f-09d979257104, name=ERS-060
(assert (! (>= log_storage 45.0) :named ERS_ERS_060))
; id=91f034a8-9f96-4fbb-98b9-4b2c307e98eb, name=ERS-061
(assert (! (< ground_speed 171.0) :named ERS_ERS_061))
; id=25dbfe1c-c47e-49d4-bb43-2d5533fdae92, name=ERS-062
(assert (! (> longitudinal_accel 3.5) :named ERS_ERS_062))
; id=51af021a-5467-4106-9699-0fe4c3f6846f, name=ERS-063
(assert (! (<= brake_distance 42.0) :named ERS_ERS_063))
; id=fe02e103-f81c-49d4-8745-ac87bb1c2a4c, name=ERS-064
(assert (! (<= curb_to_curb_radius 6.0) :named ERS_ERS_064))
; id=83c558dd-dd9c-4439-8d29-fbeab86bf6d7, name=ERS-065
(assert (! (>= inflation_pressure 276.0) :named ERS_ERS_065))
; id=779c070a-95d8-4cf2-ba18-bd7985e2ec16, name=ERS-066
(assert (! (< curb_weight 1360.0) :named ERS_ERS_066))
; id=8ed4d25e-cee9-4de6-af3e-0c1c941c4a06, name=ERS-067
(assert (! (> axle_distance 2430.0) :named ERS_ERS_067))
; id=de05ad57-a1fb-4020-acef-0387732880d2, name=ERS-068
(assert (! (<= ride_height 133.0) :named ERS_ERS_068))
; id=c9ef974d-1806-4dd0-9217-33e23d38f4ae, name=ERS-069
(assert (! (<= cargo_capacity 450.0) :named ERS_ERS_069))
; id=0091cea0-70b5-4e5d-b08b-e214b5e6c6db, name=ERS-070
(assert (! (>= crank_torque 336.0) :named ERS_ERS_070))
; id=0f602e8d-bfb2-47c1-a86a-8ce5cc53876f, name=ERS-071
(assert (! (< output_power 165.0) :named ERS_ERS_071))
; id=ed130481-983e-4555-965a-0a87eb9df2e5, name=ERS-072
(assert (! (> tank_volume 63.0) :named ERS_ERS_072))
; id=e879d1ab-9bca-4386-9f67-4f502fed37de, name=ERS-073
(assert (! (<= bus_voltage 340.0) :named ERS_ERS_073))
; id=da313e3a-ece8-49bb-8197-bc328aac0b5a, name=ERS-074
(assert (! (<= bus_current 270.0) :named ERS_ERS_074))
; id=1573d9b6-d3a8-42f1-ba0f-f3b7381c9d0e, name=ERS-075
(assert (! (>= soc 76.0) :named ERS_ERS_075))
; id=f22ce514-65a3-494c-8aaa-651594322691, name=ERS-076
(assert (! (< sample_frequency 100.0) :named ERS_ERS_076))
; id=044034c0-0fcf-4711-be43-6488ec715650, name=ERS-077
(assert (! (> bus_speed 525.0) :named ERS_ERS_077))
; id=a97f2c6e-88b4-4980-9f42-03b83a259be3, name=ERS-078
(assert (! (<= startup_latency 880.0) :named ERS_ERS_078))
; id=70ca26c8-f130-4de2-9885-892ac1094c38, name=ERS-079
(assert (! (<= ram_usage 589.0) :named ERS_ERS_079))
; id=6d9939e4-170c-4312-9f7e-3d5b9a255e9b, name=ERS-080
(assert (! (>= processor_load 63.75) :named ERS_ERS_080))
; id=0127a2f6-2c33-4e58-8566-95cc6db926f2, name=ERS-081
(assert (! (< latency 45.0) :named ERS_ERS_081))
; id=e61489fa-79a8-4a86-9d91-22bd8b4ebf0e, name=ERS-082
(assert (! (> link_delay 19.0) :named ERS_ERS_082))
; id=16d864d0-9fb1-41d4-af15-2e736eb08c35, name=ERS-083
(assert (! (<= frame_drop_rate 0.1) :named ERS_ERS_083))
; id=9c4e4ba3-d8bf-4490-9707-f9a282496230, name=ERS-084
(assert (! (<= image_size 2016000.0) :named ERS_ERS_084))
; id=f3846fc3-93b1-43fd-af7e-ae2c7cf2f092, name=ERS-085
(assert (! (>= render_rate 66.0) :named ERS_ERS_085))
; id=18d31990-a46c-43eb-8970-3c7392201e05, name=ERS-086
(assert (! (< control_rate 115.0) :named ERS_ERS_086))
; id=30615a0f-0c25-47b9-973e-45b04d1b5afc, name=ERS-087
(assert (! (> detection_confidence 80.75) :named ERS_ERS_087))
; id=2a0125a8-125e-4825-b11b-8811e6c70763, name=ERS-088
(assert (! (<= map_staleness 6.0) :named ERS_ERS_088))
; id=f7d5073e-56f2-4868-8a61-221e8833a9f8, name=ERS-089
(assert (! (<= download_throughput 11.0) :named ERS_ERS_089))
; id=ee49cd96-18b5-4940-9290-e78ac5beea65, name=ERS-090
(assert (! (>= telemetry_storage 50.0) :named ERS_ERS_090))
; id=34bd6967-8698-48f6-bd59-2f29fa1d7bda, name=ERS-091
(assert (! (< vehicle_speed 189.0) :named ERS_ERS_091))
; id=d2e0cd47-345c-4156-830e-3cd338d76be9, name=ERS-092
(assert (! (> acceleration 3.85) :named ERS_ERS_092))
; id=d650eb27-20af-4748-bd74-391f70584797, name=ERS-093
(assert (! (<= stopping_distance 46.0) :named ERS_ERS_093))
; id=af539c45-0ad7-4375-b102-4770726cbcc2, name=ERS-094
(assert (! (<= turning_radius 5.0) :named ERS_ERS_094))
; id=591a0903-ba36-4dd8-8f69-562ef00fbec2, name=ERS-095
(assert (! (>= tire_pressure 216.0) :named ERS_ERS_095))
; id=2850c3e8-a3fe-4403-b192-a635c8569d88, name=ERS-096
(assert (! (< vehicle_mass 1520.0) :named ERS_ERS_096))
; id=f8a2a434-ba3a-4c67-8e97-abf90dbb897a, name=ERS-097
(assert (! (> wheelbase 2700.0) :named ERS_ERS_097))
; id=b009f5c3-780a-40cf-8bcb-4013087bfb68, name=ERS-098
(assert (! (<= ground_clearance 147.0) :named ERS_ERS_098))
; id=e44678c0-6a01-40cb-ade1-d27b1f9bcecc, name=ERS-099
(assert (! (<= trunk_volume 495.0) :named ERS_ERS_099))
; id=2b6cd430-5967-4aa7-bc16-ff604972b3cd, name=ERS-100
(assert (! (>= engine_torque 368.0) :named ERS_ERS_100))

; ===== Document: SRS =====
; id=d288e2ce-1ddd-409f-9a03-692f3c03fa25, name=SRS-001
(assert (! (>= ground_speed 200.0) :named SRS_SRS_001))
; id=75dd88f9-c831-44f8-9ed9-3365935ed726, name=SRS-002
(assert (! (< vehicle_speed 153.0) :named SRS_SRS_002))
; id=ab4a9a7e-c9b4-4aa7-a0b3-cbdbeb458e80, name=SRS-003
(assert (! (> acceleration 3.15) :named SRS_SRS_003))
; id=f452f6eb-6308-4394-9ea3-3e5bb9d2fef7, name=SRS-004
(assert (! (<= stopping_distance 38.0) :named SRS_SRS_004))
; id=719dd65c-9681-460a-ad1c-a0084dfb6ad2, name=SRS-005
(assert (! (<= turning_radius 6.0) :named SRS_SRS_005))
; id=62f025a4-d124-4e5c-b15f-65cb0bd3f820, name=SRS-006
(assert (! (>= tire_pressure 252.0) :named SRS_SRS_006))
; id=235e325b-7fc7-44bf-b854-e37dd4700baa, name=SRS-007
(assert (! (< vehicle_mass 1760.0) :named SRS_SRS_007))
; id=2537de5b-25c0-4e71-8be5-37190678aae6, name=SRS-008
(assert (! (> wheelbase 3105.0) :named SRS_SRS_008))
; id=b7c0b377-557a-4289-9bdd-f32b94337928, name=SRS-009
(assert (! (<= ground_clearance 119.0) :named SRS_SRS_009))
; id=ce50d9c5-8bb1-4dfe-8e95-10b230ecc226, name=SRS-010
(assert (! (<= trunk_volume 405.0) :named SRS_SRS_010))
; id=1fa62a4c-bb69-4707-b3c9-470f9799743e, name=SRS-011
(assert (! (>= engine_torque 304.0) :named SRS_SRS_011))
; id=f7deb7da-a74f-45d4-9ae2-ad215d5e29ac, name=SRS-012
(assert (! (< engine_power 150.0) :named SRS_SRS_012))
; id=c93e0d9c-a488-4bc5-9ea8-f37351feaee6, name=SRS-013
(assert (! (> fuel_tank_capacity 58.0) :named SRS_SRS_013))
; id=5c429a94-3f43-4ed2-8ea8-0eb6045f19ba, name=SRS-014
(assert (! (<= battery_voltage 440.0) :named SRS_SRS_014))
; id=fb12fcaa-f079-4d5a-9929-8127516f299a, name=SRS-015
(assert (! (<= battery_current 345.0) :named SRS_SRS_015))
; id=ec46e4cc-ae63-4d84-a885-48e90d83f880, name=SRS-016
(assert (! (>= state_of_charge 68.0) :named SRS_SRS_016))
; id=17e87021-7d5c-4c1e-9f61-9f8dfcaf43f8, name=SRS-017
(assert (! (< sensor_sampling_rate 90.0) :named SRS_SRS_017))
; id=131158c0-6f2e-48c4-bd8e-9d6404256638, name=SRS-018
(assert (! (> can_bitrate 475.0) :named SRS_SRS_018))
; id=7885483b-0703-43b3-9cb4-b4a1a67c972c, name=SRS-019
(assert (! (<= ecu_boot_time 800.0) :named SRS_SRS_019))
; id=c9f14eb7-b81b-4b9c-82d9-428768fe8f68, name=SRS-020
(assert (! (<= memory_usage 538.0) :named SRS_SRS_020))
; id=20c861f7-d47c-452b-957b-8304459f791e, name=SRS-021
(assert (! (>= cpu_utilization 82.5) :named SRS_SRS_021))
; id=6b6d0db4-8a0d-4f33-88df-db2bfafd49e1, name=SRS-022
(assert (! (< response_time 57.0) :named SRS_SRS_022))
; id=750a017b-520e-482b-a1ed-d727517eaa6b, name=SRS-023
(assert (! (> network_latency 17.0) :named SRS_SRS_023))
; id=74116318-1b74-4119-80cf-3ee7bf351d9e, name=SRS-024
(assert (! (<= packet_loss 0.09) :named SRS_SRS_024))
; id=31319990-4cc8-4983-a6f6-26669ffd1582, name=SRS-025
(assert (! (<= camera_resolution 1824000.0) :named SRS_SRS_025))
; id=735c4762-aaa6-4a3f-b3f8-b238c0e836e9, name=SRS-026
(assert (! (>= frame_rate 60.0) :named SRS_SRS_026))
; id=2e2c0ed7-72b9-4954-83a4-d893c8b92788, name=SRS-027
(assert (! (< update_frequency 105.0) :named SRS_SRS_027))
; id=a8e87181-88d2-4c3f-abf5-885435451565, name=SRS-028
(assert (! (> object_detection_confidence 104.5) :named SRS_SRS_028))
; id=dddaa96a-7f28-445d-89a6-dcb631958757, name=SRS-029
(assert (! (<= map_update_age 8.0) :named SRS_SRS_029))
; id=25eb03d8-4b56-4e97-a0ef-1eff9dcf7940, name=SRS-030
(assert (! (<= ota_download_speed 10.0) :named SRS_SRS_030))
; id=530c6be0-386c-46b8-a4a6-87d62cb9a430, name=SRS-031
(assert (! (>= log_storage 45.0) :named SRS_SRS_031))
; id=c5fd320e-a8f3-47c4-838a-ba8ea85ccab4, name=SRS-032
(assert (! (< ground_speed 171.0) :named SRS_SRS_032))
; id=a11668ea-d582-4605-9bf1-99c373d6306a, name=SRS-033
(assert (! (> longitudinal_accel 3.5) :named SRS_SRS_033))
; id=0b59881f-e4c8-4b06-91db-9c5246fabbdb, name=SRS-034
(assert (! (<= brake_distance 42.0) :named SRS_SRS_034))
; id=e6c86d38-cce3-4963-8b97-8b2f30a125dd, name=SRS-035
(assert (! (<= curb_to_curb_radius 6.0) :named SRS_SRS_035))
; id=7e5c9e71-a910-4c9f-99ea-a5e283266246, name=SRS-036
(assert (! (>= inflation_pressure 276.0) :named SRS_SRS_036))
; id=cad759b6-128b-49f2-86ab-2a100e5f5269, name=SRS-037
(assert (! (< curb_weight 1360.0) :named SRS_SRS_037))
; id=7471074c-31bc-4f56-8e7c-41d14cfbc13d, name=SRS-038
(assert (! (> axle_distance 2430.0) :named SRS_SRS_038))
; id=ce7642ae-28f0-4293-87d7-b5cfccf939c7, name=SRS-039
(assert (! (<= ride_height 133.0) :named SRS_SRS_039))
; id=b1ab4f06-8489-48ba-b6c0-33c92d90c148, name=SRS-040
(assert (! (<= cargo_capacity 450.0) :named SRS_SRS_040))
; id=bf693d43-e648-409d-a6f5-56459f771c33, name=SRS-041
(assert (! (>= crank_torque 336.0) :named SRS_SRS_041))
; id=0cc80be8-4c64-4cc7-af70-b8eb12e3a401, name=SRS-042
(assert (! (< output_power 165.0) :named SRS_SRS_042))
; id=6a91be3e-6d75-4ee9-a3cd-62ee4f3fde67, name=SRS-043
(assert (! (> tank_volume 63.0) :named SRS_SRS_043))
; id=32ff12fc-6858-4300-9018-3881c45f23fd, name=SRS-044
(assert (! (<= bus_voltage 340.0) :named SRS_SRS_044))
; id=79d9b185-1394-4012-a29c-bc5401ec0d73, name=SRS-045
(assert (! (<= bus_current 270.0) :named SRS_SRS_045))
; id=55a420db-9f05-43b3-962b-13145d275fc5, name=SRS-046
(assert (! (>= soc 76.0) :named SRS_SRS_046))
; id=7a0bc919-523e-4370-816b-8df3134ac89f, name=SRS-047
(assert (! (< sample_frequency 100.0) :named SRS_SRS_047))
; id=30ac2ff6-7db2-494f-931c-2ba3f7d2b8f5, name=SRS-048
(assert (! (> bus_speed 525.0) :named SRS_SRS_048))
; id=9da3926c-fc34-4683-a683-1906bf1ba601, name=SRS-049
(assert (! (<= startup_latency 880.0) :named SRS_SRS_049))
; id=e235ed43-7ec6-4d37-82f3-d8fd7a25a887, name=SRS-050
(assert (! (<= ram_usage 589.0) :named SRS_SRS_050))
; id=6b20c6e6-9b80-4730-a503-cfc5b74df887, name=SRS-051
(assert (! (>= processor_load 63.75) :named SRS_SRS_051))
; id=23c32269-b088-46dd-bf8d-3889a00f5efb, name=SRS-052
(assert (! (< latency 45.0) :named SRS_SRS_052))
; id=75f944c1-d35d-492c-a1c8-8fd8480b251a, name=SRS-053
(assert (! (> link_delay 19.0) :named SRS_SRS_053))
; id=2894e221-d2fa-4f3c-835e-ba24d35ac109, name=SRS-054
(assert (! (<= frame_drop_rate 0.1) :named SRS_SRS_054))
; id=4d721800-43a8-42ae-85c0-30adf6dc69d3, name=SRS-055
(assert (! (<= image_size 2016000.0) :named SRS_SRS_055))
; id=5d6a26ea-b953-45ec-8ce2-9195a2ca9014, name=SRS-056
(assert (! (>= render_rate 66.0) :named SRS_SRS_056))
; id=006f4b86-50ad-4975-999b-45592174abb1, name=SRS-057
(assert (! (< control_rate 115.0) :named SRS_SRS_057))
; id=80b72f36-061f-4709-aeb3-09486a694abe, name=SRS-058
(assert (! (> detection_confidence 80.75) :named SRS_SRS_058))
; id=9dc923ad-264a-435a-8781-7c18a4ab58df, name=SRS-059
(assert (! (<= map_staleness 6.0) :named SRS_SRS_059))
; id=a1b8e45a-530d-4c57-b040-a450bf44d937, name=SRS-060
(assert (! (<= download_throughput 11.0) :named SRS_SRS_060))
; id=895bf79d-1020-4762-95a2-5bca4ddd9611, name=SRS-061
(assert (! (>= telemetry_storage 50.0) :named SRS_SRS_061))
; id=362438ef-4f6d-4a41-9ed3-e4cb2e41dd60, name=SRS-062
(assert (! (< vehicle_speed 189.0) :named SRS_SRS_062))
; id=cceaea25-655f-4155-a174-f3e17434fac3, name=SRS-063
(assert (! (> acceleration 3.85) :named SRS_SRS_063))
; id=e349d4c3-a22d-4621-ad4e-d8c161c046bb, name=SRS-064
(assert (! (<= stopping_distance 46.0) :named SRS_SRS_064))
; id=a586919d-238b-4de2-9849-d7555668b197, name=SRS-065
(assert (! (<= turning_radius 5.0) :named SRS_SRS_065))
; id=26f67d62-7906-4bd0-9ca3-722c28f3da7e, name=SRS-066
(assert (! (>= tire_pressure 216.0) :named SRS_SRS_066))
; id=5c337b9c-084b-4f18-9818-75fa8afb6e84, name=SRS-067
(assert (! (< vehicle_mass 1520.0) :named SRS_SRS_067))
; id=9053eb62-6521-4511-9c61-01fb78412835, name=SRS-068
(assert (! (> wheelbase 2700.0) :named SRS_SRS_068))
; id=806ac5fa-bd7a-457f-99c0-fd8a07a81a83, name=SRS-069
(assert (! (<= ground_clearance 147.0) :named SRS_SRS_069))
; id=004ce68e-a794-4fdf-89c1-91d41a219d17, name=SRS-070
(assert (! (<= trunk_volume 495.0) :named SRS_SRS_070))
; id=0b45ae47-e375-482e-988b-a89b6ab30775, name=SRS-071
(assert (! (>= engine_torque 368.0) :named SRS_SRS_071))
; id=1782f5c8-ca1d-4224-b494-944394a71b6a, name=SRS-072
(assert (! (< engine_power 128.0) :named SRS_SRS_072))
; id=2857c048-cec5-4a24-9577-576b71144d89, name=SRS-073
(assert (! (> fuel_tank_capacity 50.0) :named SRS_SRS_073))
; id=9019aa13-5d54-4203-a00b-22fd1c2ed0cb, name=SRS-074
(assert (! (<= battery_voltage 380.0) :named SRS_SRS_074))
; id=3b02c3fc-cdbc-49c6-bafe-7af8a4fc2655, name=SRS-075
(assert (! (<= battery_current 300.0) :named SRS_SRS_075))
; id=60d20624-f250-4c12-9d66-8d5dafe3a697, name=SRS-076
(assert (! (>= state_of_charge 84.0) :named SRS_SRS_076))
; id=08dcc116-2d0a-4f7e-a38a-9a482fbdbc7f, name=SRS-077
(assert (! (< sensor_sampling_rate 110.0) :named SRS_SRS_077))
; id=8bdaadfd-8278-43bf-b498-4092d78261d2, name=SRS-078
(assert (! (> can_bitrate 575.0) :named SRS_SRS_078))
; id=f2cb55bd-cdaf-44fd-b3c0-6f63a4c6f648, name=SRS-079
(assert (! (<= ecu_boot_time 680.0) :named SRS_SRS_079))
; id=7d14aabb-3e05-48a3-9e94-abe11433fcf6, name=SRS-080
(assert (! (<= memory_usage 461.0) :named SRS_SRS_080))
; id=49b9fe9e-8d63-48fa-919a-5b55621022e8, name=SRS-081
(assert (! (>= cpu_utilization 71.25) :named SRS_SRS_081))
; id=ff7f0edc-2bd8-49ca-a433-bd4de4a7dd56, name=SRS-082
(assert (! (< response_time 50.0) :named SRS_SRS_082))
; id=25aaa7f4-ac28-4325-ac25-d34304d61cfd, name=SRS-083
(assert (! (> network_latency 21.0) :named SRS_SRS_083))
; id=7f0422e6-4942-4864-829c-72a25b3981e9, name=SRS-084
(assert (! (<= packet_loss 0.11) :named SRS_SRS_084))
; id=eb97da27-a8f6-43a7-862f-cb4257f18252, name=SRS-085
(assert (! (<= camera_resolution 2208000.0) :named SRS_SRS_085))
; id=83668276-4527-42c2-8c9a-9e6d99eea27a, name=SRS-086
(assert (! (>= frame_rate 51.0) :named SRS_SRS_086))
; id=eeca32cb-49ec-42bf-88cd-9c429acdbca5, name=SRS-087
(assert (! (< update_frequency 90.0) :named SRS_SRS_087))
; id=cfd2edad-e695-4f1b-90d7-c371a5544435, name=SRS-088
(assert (! (> object_detection_confidence 90.25) :named SRS_SRS_088))
; id=3324fd30-e793-4a37-bf7e-8818072392b1, name=SRS-089
(assert (! (<= map_update_age 7.0) :named SRS_SRS_089))
; id=55e1b8b6-7119-4da7-bf04-447d95b18962, name=SRS-090
(assert (! (<= ota_download_speed 13.0) :named SRS_SRS_090))
; id=9a59a963-1c0d-4639-bf29-a942a376a272, name=SRS-091
(assert (! (>= log_storage 55.0) :named SRS_SRS_091))
; id=d0df3f50-2e24-4236-a9d1-bab80e8d66d6, name=SRS-092
(assert (! (< ground_speed 207.0) :named SRS_SRS_092))
; id=e0b5560a-2f15-4f88-bef1-2ac076e823e9, name=SRS-093
(assert (! (> longitudinal_accel 2.98) :named SRS_SRS_093))
; id=0bd18ad4-92b9-4ffd-b332-d249f029279a, name=SRS-094
(assert (! (<= brake_distance 36.0) :named SRS_SRS_094))
; id=9a1ffe25-6159-4270-94f0-53c8f7f69db6, name=SRS-095
(assert (! (<= curb_to_curb_radius 5.0) :named SRS_SRS_095))
; id=d9819c87-d852-4fc7-ba00-ca48168cf9fc, name=SRS-096
(assert (! (>= inflation_pressure 240.0) :named SRS_SRS_096))
; id=4e6fcb52-ca71-40fc-bf0f-29e73b728d04, name=SRS-097
(assert (! (< curb_weight 1680.0) :named SRS_SRS_097))
; id=53b1aec4-34fa-407e-8cc1-11537431c233, name=SRS-098
(assert (! (> axle_distance 2970.0) :named SRS_SRS_098))
; id=59d4a3dc-854b-4605-965a-901a78d21b2c, name=SRS-099
(assert (! (<= ride_height 161.0) :named SRS_SRS_099))
; id=5350ab7c-822a-4f98-bb64-ef905d43b656, name=SRS-100
(assert (! (<= cargo_capacity 382.0) :named SRS_SRS_100))

(check-sat)
(get-model)
(get-unsat-core)
(exit)
