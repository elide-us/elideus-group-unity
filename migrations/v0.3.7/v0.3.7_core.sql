-- v0.3.7_core.sql: 0.3.6 -> 0.3.7. Notes: TheOracleMCP entry CFBE2DCC-2625-466A-B528-9298783D4CAA.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the client provider as populate reflects it.
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[modules] WHERE [key_guid] = 'C570C999-AF60-5905-A929-6B86EC8F8A85') INSERT INTO [etg].[modules] ([key_guid], [ref_package_guid], [ref_component_guid], [ref_role_enum_guid], [pub_name], [pub_is_abstract], [pub_notes]) VALUES ('C570C999-AF60-5905-A929-6B86EC8F8A85', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'ED7729FD-B47B-5693-A6F1-11059DA946A8', '9480AC47-B595-56BA-AD1D-0BE179EAC330', N'ClientGatewayProvider', 0, N'server/core/gateway_execution_providers/client_gateway_provider.py');
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_models] WHERE [key_guid] = '8969C03A-570C-543B-A557-EF9306250A00') INSERT INTO [etg].[modules_models] ([key_guid], [ref_package_guid], [pub_name], [pub_notes]) VALUES ('8969C03A-570C-543B-A557-EF9306250A00', 'F1954052-001D-5818-90DC-1953ADA7ABA1', N'path_input', NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_models_fields] WHERE [key_guid] = 'C464A236-5231-5213-B2F5-14936F42961C') INSERT INTO [etg].[modules_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [ref_type_model_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_is_collection], [pub_default_value], [pub_max_length]) VALUES ('C464A236-5231-5213-B2F5-14936F42961C', 'F1954052-001D-5818-90DC-1953ADA7ABA1', '8969C03A-570C-543B-A557-EF9306250A00', '5F1D4397-6FDF-501F-8200-2C80F842C226', NULL, N'path', 1, 0, 0, NULL, NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_functions] WHERE [key_guid] = '85BA1AB1-9B40-5082-9597-AEB8483477A5') INSERT INTO [etg].[modules_functions] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_name], [pub_is_async], [pub_notes]) VALUES ('85BA1AB1-9B40-5082-9597-AEB8483477A5', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'C570C999-AF60-5905-A929-6B86EC8F8A85', '8969C03A-570C-543B-A557-EF9306250A00', '237D869B-818A-57D0-A6DD-EB2F3F689F94', N'get_page', 1, N'DEFECT untyped: return: Response');
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_dependencies] WHERE [key_guid] = 'BE46F86A-9F12-5CF0-A652-BBE8345BE126') INSERT INTO [etg].[modules_dependencies] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_dependency_guid], [ref_kind_enum_guid]) VALUES ('BE46F86A-9F12-5CF0-A652-BBE8345BE126', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'C570C999-AF60-5905-A929-6B86EC8F8A85', '2862A94C-6C81-520A-826F-CFA9BBE0529D', '5F2B6BC8-AEF7-5FD4-B44A-D1944BCBD9B1');
GO

-- =====================================================================
-- Batch 2: the last address: the built page, for every path no other address answers.
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[http_routes] WHERE [key_guid] = 'F5AC4E96-7D59-5A38-A353-212D393CF6EA') INSERT INTO [etg].[http_routes] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_kind_enum_guid], [ref_mode_enum_guid], [ref_ecosystem_enum_guid], [pub_ordinal], [pub_path], [pub_name], [pub_notes]) VALUES ('F5AC4E96-7D59-5A38-A353-212D393CF6EA', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'C570C999-AF60-5905-A929-6B86EC8F8A85', '9AD3A001-BABF-549F-AE39-E464CF53C409', 'A55B89BC-118F-5ECF-A20A-7650473D48B4', '846DE40B-6B5C-5108-A655-C635F478CAE5', 16, N'/{path:path}', N'get_page', N'The client''s page at every path no other address answers; last, so it is matched last. The page asks for its route through /rpc.');
IF NOT EXISTS (SELECT 1 FROM [etg].[http_routes_methods] WHERE [key_guid] = 'B5F84D30-62AF-5989-8D0A-416A118C2AEB') INSERT INTO [etg].[http_routes_methods] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_method_enum_guid]) VALUES ('B5F84D30-62AF-5989-8D0A-416A118C2AEB', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'F5AC4E96-7D59-5A38-A353-212D393CF6EA', '631D5075-AB64-5BE6-B945-288CEF4B728F');
IF NOT EXISTS (SELECT 1 FROM [etg].[http_routes_modules_functions] WHERE [key_guid] = '79D87091-F521-5DBD-AFD8-1D982F8B9F2F') INSERT INTO [etg].[http_routes_modules_functions] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_module_function_guid]) VALUES ('79D87091-F521-5DBD-AFD8-1D982F8B9F2F', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'F5AC4E96-7D59-5A38-A353-212D393CF6EA', '85BA1AB1-9B40-5082-9597-AEB8483477A5');
IF NOT EXISTS (SELECT 1 FROM [etg].[http_routes_models] WHERE [key_guid] = '80B1E1A7-1567-5D1F-AD3C-6A193DA6B1E9') INSERT INTO [etg].[http_routes_models] ([key_guid], [ref_package_guid], [ref_route_guid], [ref_request_enum_guid], [ref_response_enum_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_notes]) VALUES ('80B1E1A7-1567-5D1F-AD3C-6A193DA6B1E9', 'F1954052-001D-5818-90DC-1953ADA7ABA1', 'F5AC4E96-7D59-5A38-A353-212D393CF6EA', 'B49D3A49-4C7E-553D-845D-1659708FE398', '42F94FF8-13E3-516F-AF51-248652154F56', '05506C78-6F5E-5183-9DD1-FA5BABBC66CB', '05506C78-6F5E-5183-9DD1-FA5BABBC66CB', N'The path is the client''s own. Answers the client''s page, react_app/index.html, or a plain 404 under the first segment of another declared address.');
GO

-- =====================================================================
-- Batch 3: the note of urn:auth:oauth:callback:1: it also completes a browser's sign-in.
-- =====================================================================
UPDATE [etg].[urn_functions] SET [pub_notes] = N'Finish a sign-in an identity provider sent back: return to an MCP client with a code, or complete a browser''s own sign-in and return to the page with its session: AuthOperationsModule.callback.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '71C289E9-1B65-599B-9ECF-B5743D3EA3CC';
GO

-- =====================================================================
-- Version: core takes 0.3.7. The database version moves with the last script of the version.
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules] WHERE [key_guid] IN ('C570C999-AF60-5905-A929-6B86EC8F8A85')) = 1) SET @failed = N'guard 1: the 1 modules rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models] WHERE [key_guid] IN ('8969C03A-570C-543B-A557-EF9306250A00')) = 1) SET @failed = N'guard 2: the 1 modules_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models_fields] WHERE [key_guid] IN ('C464A236-5231-5213-B2F5-14936F42961C')) = 1) SET @failed = N'guard 3: the 1 modules_models_fields rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_functions] WHERE [key_guid] IN ('85BA1AB1-9B40-5082-9597-AEB8483477A5')) = 1) SET @failed = N'guard 4: the 1 modules_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_dependencies] WHERE [key_guid] IN ('BE46F86A-9F12-5CF0-A652-BBE8345BE126')) = 1) SET @failed = N'guard 5: the 1 modules_dependencies rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes] WHERE [key_guid] IN ('F5AC4E96-7D59-5A38-A353-212D393CF6EA')) = 1) SET @failed = N'guard 6: the 1 http_routes rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_methods] WHERE [key_guid] IN ('B5F84D30-62AF-5989-8D0A-416A118C2AEB')) = 1) SET @failed = N'guard 7: the 1 http_routes_methods rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_modules_functions] WHERE [key_guid] IN ('79D87091-F521-5DBD-AFD8-1D982F8B9F2F')) = 1) SET @failed = N'guard 8: the 1 http_routes_modules_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[http_routes_models] WHERE [key_guid] IN ('80B1E1A7-1567-5D1F-AD3C-6A193DA6B1E9')) = 1) SET @failed = N'guard 9: the 1 http_routes_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[urn_functions] WHERE [key_guid] = '71C289E9-1B65-599B-9ECF-B5743D3EA3CC' AND CHARINDEX(N'complete a browser', [pub_notes]) > 0) = 1) SET @failed = N'guard 10: the callback note holds its new text';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.7', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.7: core keeps its version; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
