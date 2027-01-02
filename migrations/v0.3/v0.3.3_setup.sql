-- v0.3.3_setup.sql: 0.3.2 -> 0.3.3. Notes: TheOracleMCP entry 4B0BC228-70D0-4A24-8A41-0E17FF356952.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the setup module as populate reflects it: where Microsoft returns to, and the operations of the administrator step.
-- =====================================================================
INSERT INTO [etg].[modules_models] ([key_guid], [ref_package_guid], [pub_name], [pub_notes]) VALUES ('92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '3051B31E-E885-52A0-A68A-2643EF82A8EC', N'code_state_error_input', NULL);
INSERT INTO [etg].[modules_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [ref_type_model_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_is_collection], [pub_default_value], [pub_max_length]) VALUES ('A96F332B-180E-5749-929A-E382A0A03856', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '5F1D4397-6FDF-501F-8200-2C80F842C226', NULL, N'code', 1, 1, 0, NULL, NULL);
INSERT INTO [etg].[modules_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [ref_type_model_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_is_collection], [pub_default_value], [pub_max_length]) VALUES ('136671E1-F207-5EB5-9195-7D403886764C', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '5F1D4397-6FDF-501F-8200-2C80F842C226', NULL, N'state', 2, 1, 0, NULL, NULL);
INSERT INTO [etg].[modules_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [ref_type_model_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_is_collection], [pub_default_value], [pub_max_length]) VALUES ('864F4C0E-5CF8-5EBF-B4FF-303FBBDE93D2', '3051B31E-E885-52A0-A68A-2643EF82A8EC', '92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '5F1D4397-6FDF-501F-8200-2C80F842C226', NULL, N'error', 3, 1, 0, NULL, NULL);
INSERT INTO [etg].[modules_functions] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_name], [pub_is_async], [pub_notes]) VALUES ('CCE22A84-EAEC-563F-90CE-736101BCB015', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', '92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '237D869B-818A-57D0-A6DD-EB2F3F689F94', N'complete_sign_in', 1, N'DEFECT untyped: return: Response');
INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('66BC954E-105F-5C3F-80A0-7F199F2EE8B5', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', '7ABD9CB1-0915-5511-812D-9C8A41CD581D');
INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('17DCF05A-1FC4-54CA-AB9D-2ECB50E787BC', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', '4C3FF75E-46DD-5125-B6A4-A156234B40F8');
INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('B4A11DD7-481E-5D8C-898E-C94F147EA458', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', 'EAA97371-1477-53F1-9142-45053BD9124E');
INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('D40F945D-3CB9-5DCD-985C-7367230C406C', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', 'A4D25540-5998-5C4D-B053-162FB0869911');
INSERT INTO [etg].[modules_db_operations] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_operation_guid]) VALUES ('5F30A0EA-CE1C-516F-A011-6AE3AE85BEC5', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', 'A00797F9-9883-566C-9432-670E9D7A9C71');
GO

-- =====================================================================
-- Batch 2: the sites setup's lines moved to.
-- =====================================================================
UPDATE [etg].[primitives_libraries_functions] SET [pub_notes] = N'Kind: property. Sites: server/setup/setup_module.py:102. The app''s router; only its routes list is touched, emptied in setup mode so that the setup page is the whole site; JSON_DOC.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'BEB6E8F4-9B08-5114-9A07-B1E29FF431EA';
UPDATE [etg].[primitives_libraries_functions] SET [pub_notes] = N'Kind: call. Sites: server/core/gateway_execution_module.py:287; server/setup/setup_module.py:103,104,106. Binds one address to the method that answers it: the gateway''s from the LIVE rows of etg.http_routes, setup''s own three by hand. param endpoint: Callable[..., Any] (the provider''s bound method); a callable, JSON_DOC. params methods: list[str] | None and name: str | None (the row''s methods and name). return: None. The endpoint it registers is the listener fastapi.routing.APIRoute.endpoint.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8F72100F-EC93-5EA3-A30B-D741289BCE23';
UPDATE [etg].[primitives_libraries_functions] SET [pub_notes] = N'Kind: constructor. Sites: server/core/gateway_execution_providers/oauth_gateway_provider.py:107; server/setup/setup_module.py:132. param headers: Mapping[str, str] | None; JSON_DOC. Re-export of starlette.responses.HTMLResponse.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'FD0376CA-1E69-5CFC-9677-2BE99AB22FD4';
UPDATE [etg].[primitives_libraries_functions] SET [pub_notes] = N'Kind: constructor. Sites: server/core/gateway_execution_providers/oauth_gateway_provider.py:106; server/setup/setup_module.py:140,142,153. status_code is passed as 302 by OAuth and 303 by setup. Re-export of starlette.responses.RedirectResponse.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '0B1E4F5B-C385-5D15-934F-1524D5CFF606';
GO

-- =====================================================================
-- Batch 3: the address Microsoft returns to in setup mode, and its contract.
-- =====================================================================
INSERT INTO [etg].[http_routes] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_kind_enum_guid], [ref_mode_enum_guid], [ref_ecosystem_enum_guid], [pub_ordinal], [pub_path], [pub_name], [pub_notes]) VALUES ('FBDF2C6A-4E06-5629-859F-814B4D7A0AD2', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'ED336D9C-614D-57F0-9393-C0AF403AC864', '9AD3A001-BABF-549F-AE39-E464CF53C409', '25CAB491-0ACC-54CC-BAE0-46ADF0038079', 'DE05100F-5B9E-5BC2-958E-90DB68105DA5', 12, N'/oauth/callback/microsoft', N'setup_sign_in', N'Where Microsoft sends the browser back while setup signs the administrator in: the redirect registered with it, ENTRA_AUTH_REDIRECT.');
INSERT INTO [etg].[http_routes_methods] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_method_enum_guid]) VALUES ('986A426B-6E68-5872-AD66-133946CC0BB6', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'FBDF2C6A-4E06-5629-859F-814B4D7A0AD2', '631D5075-AB64-5BE6-B945-288CEF4B728F');
INSERT INTO [etg].[http_routes_modules_functions] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_module_function_guid]) VALUES ('764233A8-6462-5FED-A4D8-C846AF30CFA9', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'FBDF2C6A-4E06-5629-859F-814B4D7A0AD2', 'CCE22A84-EAEC-563F-90CE-736101BCB015');
INSERT INTO [etg].[http_routes_models] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_request_enum_guid], [ref_response_enum_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_notes]) VALUES ('28E41592-D33C-55F5-9001-7369E1862571', '3051B31E-E885-52A0-A68A-2643EF82A8EC', 'FBDF2C6A-4E06-5629-859F-814B4D7A0AD2', 'B49D3A49-4C7E-553D-845D-1659708FE398', '42F94FF8-13E3-516F-AF51-248652154F56', '92E64A25-F6D2-51CE-83B5-F757EF1E86C6', '05506C78-6F5E-5183-9DD1-FA5BABBC66CB', N'code and state as Microsoft returns them, or error. Only the sign-in the page sent out is taken, and once; anything else is ignored. A redirect to /.');
UPDATE [etg].[http_routes_models] SET [pub_notes] = N'step is the step the page waits on; any other runs nothing. A redirect to /, or to Microsoft when the administrator step waits on a sign-in.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '9E1E7EFC-108B-5545-9BE3-DE17270271DB';
GO

-- =====================================================================
-- Version: the database is now at kernel 0.3.3; the three package manifest rows roll with it
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes]) = 12) SET @failed = N'guard 1: http_routes has its 12 rows';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes] WHERE [ref_mode_enum_guid] = 'A55B89BC-118F-5ECF-A20A-7650473D48B4') = 9) SET @failed = N'guard 2: 9 of them are LIVE';
IF @failed IS NULL AND NOT ((SELECT [pub_ordinal] FROM [etg].[http_routes] WHERE [key_guid] = 'FBDF2C6A-4E06-5629-859F-814B4D7A0AD2') = 12) SET @failed = N'guard 3: the sign-in''s return is at place 12';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [etg].[http_routes] AS [hr] WHERE (SELECT COUNT(*) FROM [etg].[http_routes_urn_functions] AS [hruf] WHERE [hruf].[ref_route_guid] = [hr].[key_guid]) + (SELECT COUNT(*) FROM [etg].[http_routes_models] AS [hrmo] WHERE [hrmo].[ref_route_guid] = [hr].[key_guid]) <> 1)) SET @failed = N'guard 4: every address has one contract';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models] WHERE [key_guid] IN ('92E64A25-F6D2-51CE-83B5-F757EF1E86C6')) = 1) SET @failed = N'guard 5: the 1 modules_models rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models_fields] WHERE [key_guid] IN ('A96F332B-180E-5749-929A-E382A0A03856', '136671E1-F207-5EB5-9195-7D403886764C', '864F4C0E-5CF8-5EBF-B4FF-303FBBDE93D2')) = 3) SET @failed = N'guard 6: the 3 modules_models_fields rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_functions] WHERE [key_guid] IN ('CCE22A84-EAEC-563F-90CE-736101BCB015')) = 1) SET @failed = N'guard 7: the 1 modules_functions rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_db_operations] WHERE [key_guid] IN ('66BC954E-105F-5C3F-80A0-7F199F2EE8B5', '17DCF05A-1FC4-54CA-AB9D-2ECB50E787BC', 'B4A11DD7-481E-5D8C-898E-C94F147EA458', 'D40F945D-3CB9-5DCD-985C-7367230C406C', '5F30A0EA-CE1C-516F-A011-6AE3AE85BEC5')) = 5) SET @failed = N'guard 8: the 5 modules_db_operations rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes] WHERE [key_guid] IN ('FBDF2C6A-4E06-5629-859F-814B4D7A0AD2')) = 1) SET @failed = N'guard 9: the 1 http_routes rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_methods] WHERE [key_guid] IN ('986A426B-6E68-5872-AD66-133946CC0BB6')) = 1) SET @failed = N'guard 10: the 1 http_routes_methods rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_modules_functions] WHERE [key_guid] IN ('764233A8-6462-5FED-A4D8-C846AF30CFA9')) = 1) SET @failed = N'guard 11: the 1 http_routes_modules_functions rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_models] WHERE [key_guid] IN ('28E41592-D33C-55F5-9001-7369E1862571')) = 1) SET @failed = N'guard 12: the 1 http_routes_models rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT [pub_value] FROM [dbo].[service_system_configuration] WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F') = '0.3.2') SET @failed = N'guard 13: the database version is 0.3.2';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_system_configuration] SET [pub_value] = '0.3.3', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.3', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7E203E54-5538-5C0F-B6E5-D276DCD04C36';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.3', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.3', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '3051B31E-E885-52A0-A68A-2643EF82A8EC';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.3: the version tail did not run; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
