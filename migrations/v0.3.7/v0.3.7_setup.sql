-- v0.3.7_setup.sql: 0.3.6 -> 0.3.7. Notes: TheOracleMCP entry CFBE2DCC-2625-466A-B528-9298783D4CAA.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the nine tables of the page graph join the package export set.
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '348F585A-4B0B-574F-9CB9-B9C5483A316E') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('348F585A-4B0B-574F-9CB9-B9C5483A316E', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'B4C083EE-5D8D-57C8-8260-E38B71183E6C');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '9E92D39F-44CB-56EA-B98F-8F129D4F0322') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('9E92D39F-44CB-56EA-B98F-8F129D4F0322', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '026DDCE3-169E-551A-8768-D53EBD727262');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = 'C3029B94-742A-51BC-B48B-3CEBC94A53C0') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('C3029B94-742A-51BC-B48B-3CEBC94A53C0', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '5EBB10C9-6BCF-5ABC-8C64-458A5D6926F5');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '88DDB589-1554-5289-BE5D-62D22531D036') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('88DDB589-1554-5289-BE5D-62D22531D036', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '4EA5DDF5-9E38-5906-8CA4-0202F9DBF1C9');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '99BFA729-40F8-5C78-932F-434A68B2FA24') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('99BFA729-40F8-5C78-932F-434A68B2FA24', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'EBF915A2-DF5E-5417-8568-7D7325960D79');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '175A702C-CA4D-564D-A4E0-ED136DBE9BFB') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('175A702C-CA4D-564D-A4E0-ED136DBE9BFB', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '6F725412-CE94-58A3-A62E-1DB8539B1B38');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '9F500D87-02EC-5AC6-AA86-000C6FA525EF') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('9F500D87-02EC-5AC6-AA86-000C6FA525EF', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '58D10CF9-590C-5743-B9D0-EF536FFA43EF');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '35405774-120D-5D42-8EE8-C9EBDE2B13F1') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('35405774-120D-5D42-8EE8-C9EBDE2B13F1', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '0D3113AD-93F6-5CAE-B232-571208A6B62E');
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_tables] WHERE [key_guid] = '9ADCEF11-DFE8-53A8-8EEB-AC1CB62DEF73') INSERT INTO [dbo].[service_packages_tables] ([key_guid], [ref_package_guid], [ref_table_guid]) VALUES ('9ADCEF11-DFE8-53A8-8EEB-AC1CB62DEF73', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'EC809A71-4451-5F45-B6BB-949FF600488B');
GO

-- =====================================================================
-- Version tail: the last script of 0.3.7. The database, kernel and setup take 0.3.7; memory did not change and keeps its own.
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT [pub_version] FROM [dbo].[service_packages_manifest] WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1') = '0.3.7') SET @failed = N'guard 1: package core is at 0.3.7';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules] WHERE [key_guid] IN ('C570C999-AF60-5905-A929-6B86EC8F8A85')) = 1) SET @failed = N'guard 2: the 1 modules rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models] WHERE [key_guid] IN ('8969C03A-570C-543B-A557-EF9306250A00')) = 1) SET @failed = N'guard 3: the 1 modules_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models_fields] WHERE [key_guid] IN ('C464A236-5231-5213-B2F5-14936F42961C')) = 1) SET @failed = N'guard 4: the 1 modules_models_fields rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_functions] WHERE [key_guid] IN ('85BA1AB1-9B40-5082-9597-AEB8483477A5')) = 1) SET @failed = N'guard 5: the 1 modules_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_dependencies] WHERE [key_guid] IN ('BE46F86A-9F12-5CF0-A652-BBE8345BE126')) = 1) SET @failed = N'guard 6: the 1 modules_dependencies rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes] WHERE [key_guid] IN ('F5AC4E96-7D59-5A38-A353-212D393CF6EA')) = 1) SET @failed = N'guard 7: the 1 http_routes rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_methods] WHERE [key_guid] IN ('B5F84D30-62AF-5989-8D0A-416A118C2AEB')) = 1) SET @failed = N'guard 8: the 1 http_routes_methods rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_modules_functions] WHERE [key_guid] IN ('79D87091-F521-5DBD-AFD8-1D982F8B9F2F')) = 1) SET @failed = N'guard 9: the 1 http_routes_modules_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_models] WHERE [key_guid] IN ('80B1E1A7-1567-5D1F-AD3C-6A193DA6B1E9')) = 1) SET @failed = N'guard 10: the 1 http_routes_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[urn_functions] WHERE [key_guid] = '71C289E9-1B65-599B-9ECF-B5743D3EA3CC' AND CHARINDEX(N'complete a browser', [pub_notes]) > 0) = 1) SET @failed = N'guard 11: the callback note holds its new text';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_libraries_models] WHERE [key_guid] IN ('2524AC27-CF8D-5432-A60F-1C119D3EE475', '46A7CF27-36F2-500A-A9FE-E28D6947E9FC', '06E9ADCE-3B9E-5F6C-B4BF-B49D91B0A868', '87C6C3EF-C4F4-5CAB-9785-59A2DF63E766')) = 4) SET @failed = N'guard 12: the 4 primitives_libraries_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_libraries_models_fields] WHERE [key_guid] IN ('B20D97AC-4694-5DBD-BCE7-67C7852080A7', '2CC0F422-5403-524F-BD34-7ECB5BCFD648', '23B9FD3D-F3FD-5B89-89B4-DB7478A1CD2A')) = 3) SET @failed = N'guard 13: the 3 primitives_libraries_models_fields rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_libraries_functions] WHERE [key_guid] IN ('7A58831F-6DED-5460-ABE6-CB26F0CCB01A', 'B0A2C9DB-CF9C-5DC8-B59F-920396E9A676')) = 2) SET @failed = N'guard 14: the 2 primitives_libraries_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_libraries_functions] WHERE ([key_guid] = '5C022009-CF27-5D58-8A27-BF8FC1C89E00' AND CHARINDEX(N'py:405,', [pub_notes]) > 0) OR ([key_guid] = '5A8BEFD1-6E3D-5D08-88A3-84851520BE0E' AND CHARINDEX(N'py:589.', [pub_notes]) > 0) OR ([key_guid] = '8F72100F-EC93-5EA3-A30B-D741289BCE23' AND CHARINDEX(N'py:309;', [pub_notes]) > 0) OR ([key_guid] = 'F09F6516-0DE2-545D-B2CA-B3140AEA5B0F' AND CHARINDEX(N'py:36,37.', [pub_notes]) > 0)) = 4) SET @failed = N'guard 15: the 4 library notes hold their new sites';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_manifest] WHERE [key_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63' AND [pub_version] = '0.3.7' AND [pub_is_sealed] = 1) = 1) SET @failed = N'guard 16: package reactapp is at 0.3.7 and sealed';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_elements]', N'U') IS NOT NULL) SET @failed = N'guard 17: etg.web_elements exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_elements_properties]', N'U') IS NOT NULL) SET @failed = N'guard 18: etg.web_elements_properties exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_elements_models]', N'U') IS NOT NULL) SET @failed = N'guard 19: etg.web_elements_models exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_nodes]', N'U') IS NOT NULL) SET @failed = N'guard 20: etg.web_nodes exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_nodes_parents]', N'U') IS NOT NULL) SET @failed = N'guard 21: etg.web_nodes_parents exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_nodes_literals]', N'U') IS NOT NULL) SET @failed = N'guard 22: etg.web_nodes_literals exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_nodes_bindings]', N'U') IS NOT NULL) SET @failed = N'guard 23: etg.web_nodes_bindings exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_nodes_passes]', N'U') IS NOT NULL) SET @failed = N'guard 24: etg.web_nodes_passes exists';
IF @failed IS NULL AND NOT (OBJECT_ID(N'[etg].[web_routes]', N'U') IS NOT NULL) SET @failed = N'guard 25: etg.web_routes exists';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [sys].[objects] AS [so] JOIN [sys].[tables] AS [st] ON [st].[object_id] = [so].[parent_object_id] WHERE [st].[schema_id] = SCHEMA_ID(N'etg') AND [st].[name] IN (N'web_elements', N'web_elements_properties', N'web_elements_models', N'web_nodes', N'web_nodes_parents', N'web_nodes_literals', N'web_nodes_bindings', N'web_nodes_passes', N'web_routes') AND [so].[type] IN ('PK', 'UQ', 'F')) = 47) SET @failed = N'guard 26: the tables have their 47 keys';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[components] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 27: package reactapp has its 1 components rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[components_dependencies] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 6) SET @failed = N'guard 28: package reactapp has its 6 components_dependencies rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_columns] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 67) SET @failed = N'guard 29: package reactapp has its 67 db_columns rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_constraints] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 47) SET @failed = N'guard 30: package reactapp has its 47 db_constraints rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_constraints_columns] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 51) SET @failed = N'guard 31: package reactapp has its 51 db_constraints_columns rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 6) SET @failed = N'guard 32: package reactapp has its 6 db_operations rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations_models] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 6) SET @failed = N'guard 33: package reactapp has its 6 db_operations_models rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations_models_fields] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 40) SET @failed = N'guard 34: package reactapp has its 40 db_operations_models_fields rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_tables] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 9) SET @failed = N'guard 35: package reactapp has its 9 db_tables rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 2) SET @failed = N'guard 36: package reactapp has its 2 modules rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_db_operations] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 6) SET @failed = N'guard 37: package reactapp has its 6 modules_db_operations rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_dependencies] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 9) SET @failed = N'guard 38: package reactapp has its 9 modules_dependencies rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_functions] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 4) SET @failed = N'guard 39: package reactapp has its 4 modules_functions rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 8) SET @failed = N'guard 40: package reactapp has its 8 modules_models rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models_fields] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 17) SET @failed = N'guard 41: package reactapp has its 17 modules_models_fields rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_enums] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 3) SET @failed = N'guard 42: package reactapp has its 3 primitives_enums rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[primitives_enums_types] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 43: package reactapp has its 1 primitives_enums_types rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_dependencies] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 44: package reactapp has its 1 service_packages_dependencies rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_manifest] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 45: package reactapp has its 1 service_packages_manifest rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[urn_functions] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 2) SET @failed = N'guard 46: package reactapp has its 2 urn_functions rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[urn_subdomains] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 47: package reactapp has its 1 urn_subdomains rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[urn_subdomains_entitlements] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 48: package reactapp has its 1 urn_subdomains_entitlements rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_elements] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 8) SET @failed = N'guard 49: package reactapp has its 8 web_elements rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_elements_models] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 50: package reactapp has its 1 web_elements_models rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_elements_properties] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 10) SET @failed = N'guard 51: package reactapp has its 10 web_elements_properties rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_nodes] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 26) SET @failed = N'guard 52: package reactapp has its 26 web_nodes rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_nodes_bindings] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 53: package reactapp has its 1 web_nodes_bindings rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_nodes_literals] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 35) SET @failed = N'guard 54: package reactapp has its 35 web_nodes_literals rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_nodes_parents] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 24) SET @failed = N'guard 55: package reactapp has its 24 web_nodes_parents rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_nodes_passes] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 3) SET @failed = N'guard 56: package reactapp has its 3 web_nodes_passes rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[web_routes] WHERE [ref_package_guid] = '54401618-CC05-53F1-8EA4-F7B8B47A5B63') = 1) SET @failed = N'guard 57: package reactapp has its 1 web_routes rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_tables] WHERE [key_guid] IN ('348F585A-4B0B-574F-9CB9-B9C5483A316E', '9E92D39F-44CB-56EA-B98F-8F129D4F0322', 'C3029B94-742A-51BC-B48B-3CEBC94A53C0', '88DDB589-1554-5289-BE5D-62D22531D036', '99BFA729-40F8-5C78-932F-434A68B2FA24', '175A702C-CA4D-564D-A4E0-ED136DBE9BFB', '9F500D87-02EC-5AC6-AA86-000C6FA525EF', '35405774-120D-5D42-8EE8-C9EBDE2B13F1', '9ADCEF11-DFE8-53A8-8EEB-AC1CB62DEF73')) = 9) SET @failed = N'guard 58: the 9 service_packages_tables rows exist';
IF @failed IS NULL AND NOT ((SELECT [pub_value] FROM [dbo].[service_system_configuration] WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F') IN ('0.3.6', '0.3.7')) SET @failed = N'guard 59: the database version is 0.3.6 or 0.3.7';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_system_configuration] SET [pub_value] = '0.3.7', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.7', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7E203E54-5538-5C0F-B6E5-D276DCD04C36';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.7', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3051B31E-E885-52A0-A68A-2643EF82A8EC';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.7: the version tail did not run; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
