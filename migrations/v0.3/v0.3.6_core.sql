-- v0.3.6_core.sql: 0.3.5 -> 0.3.6. Notes: TheOracleMCP entry 41D0B0A5-EAE5-4ABE-B6FF-809A3367DB29.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the RPC registry read answers each function's output model by its key, so RPC can check what a function returns.
-- =====================================================================
UPDATE [etg].[db_operations] SET [pub_query_mssql] = N'SELECT [uf].[key_guid], [ud].[pub_name] AS [pub_domain], [us].[pub_name] AS [pub_subdomain], [uf].[pub_name], [uf].[pub_version], [m].[pub_name] AS [pub_module], [mf].[pub_name] AS [pub_function], [pe].[pub_name] AS [pub_role], [mf].[pub_is_async], (SELECT [mm].[pub_name] FROM [etg].[modules_models] AS [mm] WHERE [mm].[key_guid] = [mf].[ref_input_model_guid]) AS [pub_input_model], (SELECT [mm].[pub_name] FROM [etg].[modules_models] AS [mm] WHERE [mm].[key_guid] = [mf].[ref_output_model_guid]) AS [pub_output_model], JSON_QUERY((SELECT CONCAT(N''['', STRING_AGG(CONCAT(N''"'', STRING_ESCAPE([mmf].[pub_name], ''json''), N''"''), N'','') WITHIN GROUP (ORDER BY [mmf].[pub_ordinal]), N'']'') FROM [etg].[modules_models_fields] AS [mmf] WHERE [mmf].[ref_model_guid] = [mf].[ref_input_model_guid])) AS [pub_fields], [mf].[ref_input_model_guid], [uf].[ref_package_guid], [uf].[pub_notes], [mf].[ref_output_model_guid] FROM [etg].[urn_functions] AS [uf] JOIN [etg].[urn_namespaces] AS [un] ON [un].[key_guid] = [uf].[ref_namespace_guid] JOIN [etg].[urn_domains] AS [ud] ON [ud].[key_guid] = [uf].[ref_domain_guid] JOIN [etg].[urn_subdomains] AS [us] ON [us].[key_guid] = [uf].[ref_subdomain_guid] JOIN [etg].[modules_functions] AS [mf] ON [mf].[key_guid] = [uf].[ref_module_function_guid] JOIN [etg].[modules] AS [m] ON [m].[key_guid] = [mf].[ref_module_guid] LEFT JOIN [etg].[primitives_enums] AS [pe] ON [pe].[key_guid] = [m].[ref_role_enum_guid] WHERE [un].[pub_name] = ''urn'' ORDER BY [ud].[pub_name], [us].[pub_name], [uf].[pub_name], [uf].[pub_version] FOR JSON PATH, INCLUDE_NULL_VALUES', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7232FD5B-4136-55B6-B5AD-E0FEF4328289';
INSERT INTO [etg].[db_operations_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('CD7B7394-55AD-54BF-8E77-E0408E7B6576', 'F1954052-001D-5818-90DC-1953ADA7ABA1', '2B0DF102-40B3-51BB-B420-C1B6410B4DE6', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', N'ref_output_model_guid', 16, 0, NULL, NULL, 0);
GO

-- =====================================================================
-- Batch 2: the model field read answers each primitive's TypeScript type, which make bindings writes as the canonical map spells it.
-- =====================================================================
UPDATE [etg].[db_operations] SET [pub_query_mssql] = N'SELECT [mmf].[ref_model_guid], [mmf].[ref_type_model_guid], [mmf].[pub_name], [mmf].[pub_ordinal], [mmf].[pub_is_nullable], [mmf].[pub_is_collection], [mmf].[pub_default_value], [pt].[pub_name] AS [pt_name], [pt].[pub_json_type], [pt].[pub_typescript_type] FROM [etg].[modules_models_fields] AS [mmf] LEFT JOIN [etg].[primitives_types] AS [pt] ON [pt].[key_guid] = [mmf].[ref_type_guid] ORDER BY [mmf].[ref_model_guid], [mmf].[pub_ordinal] FOR JSON PATH, INCLUDE_NULL_VALUES', [pub_notes] = N'Every module model field in order: a primitive type with its JSON type and its TypeScript type, or the model it nests. RPC types its inputs and its outputs from it, and make bindings its TypeScript.', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '31EF3208-3173-54C5-9059-C5CD7938E293';
INSERT INTO [etg].[db_operations_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_default_value], [pub_max_length], [pub_exclude_element]) VALUES ('2F9D951B-E80C-50B8-B0A9-134465637CFA', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', '242FEEBF-78A7-549F-8765-52FA9DE571E7', '5F1D4397-6FDF-501F-8200-2C80F842C226', N'pub_typescript_type', 10, 1, NULL, 64, 0);
GO

-- =====================================================================
-- Version tail: kernel and core changed and take 0.3.6; setup and memory did not and keep theirs.
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations_models_fields] WHERE [key_guid] IN ('CD7B7394-55AD-54BF-8E77-E0408E7B6576', '2F9D951B-E80C-50B8-B0A9-134465637CFA')) = 2) SET @failed = N'guard 1: the 2 db_operations_models_fields rows this script inserts exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations] WHERE ([key_guid] = '7232FD5B-4136-55B6-B5AD-E0FEF4328289' AND CHARINDEX(N'ref_output_model_guid', [pub_query_mssql]) > 0) OR ([key_guid] = '31EF3208-3173-54C5-9059-C5CD7938E293' AND CHARINDEX(N'pub_typescript_type', [pub_query_mssql]) > 0)) = 2) SET @failed = N'guard 2: the 2 db_operations rows this script updates hold their new text';
IF @failed IS NULL AND NOT ((SELECT [pub_value] FROM [dbo].[service_system_configuration] WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F') = '0.3.5') SET @failed = N'guard 3: the database version is 0.3.5';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_system_configuration] SET [pub_value] = '0.3.6', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '518CD840-0D12-5601-84EF-87FA6FA0E67F';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.6', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7E203E54-5538-5C0F-B6E5-D276DCD04C36';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.6', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F1954052-001D-5818-90DC-1953ADA7ABA1';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.6: the version tail did not run; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
