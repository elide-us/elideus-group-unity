-- v0.3.9_kernel.sql: 0.3.8 -> 0.3.9. Notes: TheOracleMCP entry C64BFE09-EBD6-4D4A-9B63-4ADAAAE2631F.
SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- =====================================================================
-- Batch 1: the unpackaged package: the data of this installation, in no package file
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_manifest] WHERE [key_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312') INSERT INTO [dbo].[service_packages_manifest] ([key_guid], [ref_package_guid], [pub_name], [pub_version], [pub_last_version], [pub_is_sealed]) VALUES ('9CF75220-E0BA-5A46-881B-C40408EFC312', '9CF75220-E0BA-5A46-881B-C40408EFC312', N'unpackaged', N'0.3.9', NULL, 1);
GO

-- =====================================================================
-- Batch 2: a row of an application table with no package is unpackaged; a contract with no package is refused
-- =====================================================================
UPDATE [dbo].[service_audit_tables] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_hosts] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_packages_manifest] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_packages_tables] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_security_entitlements] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_security_roles] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_security_roles_groups] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_system_configuration] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[service_workflow_definitions] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_accounts_entitlements] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_accounts_identities] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_accounts_roles] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_accounts_sessions] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_accounts_users] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_audit_allocations] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_audit_sequences] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_audit_transactions] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_discord_channels] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_discord_guilds] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_organizations] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_organizations_members] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_security_contexts] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_security_denials] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_workflow_history] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
UPDATE [dbo].[system_workflow_queue] SET [ref_package_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [ref_package_guid] IS NULL;
GO

IF EXISTS (SELECT 1 FROM [etg].[components] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.components holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[components_dependencies] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.components_dependencies holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_columns holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_constraints holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_constraints_columns holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_indexes] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_indexes holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_indexes_columns] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_indexes_columns holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_operations] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_operations holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_operations_models] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_operations_models holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_operations_models_fields] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_operations_models_fields holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_procedures] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_procedures holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[db_tables] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.db_tables holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[entrypoints] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.entrypoints holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[modules] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.modules holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[modules_dependencies] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.modules_dependencies holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[modules_functions] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.modules_functions holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[modules_models] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.modules_models holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[modules_models_fields] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.modules_models_fields holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_enums holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_enums_types] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_enums_types holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_libraries] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_libraries holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_libraries_functions] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_libraries_functions holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_libraries_hashes] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_libraries_hashes holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_libraries_models] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_libraries_models holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_libraries_models_fields] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_libraries_models_fields holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[primitives_types] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.primitives_types holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_domains] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_domains holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_domains_roles] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_domains_roles holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_functions] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_functions holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_namespaces] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_namespaces holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_subdomains] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_subdomains holds a contract row with no package', 1;
IF EXISTS (SELECT 1 FROM [etg].[urn_subdomains_entitlements] WHERE [ref_package_guid] IS NULL) THROW 50000, N'v0.3.9: etg.urn_subdomains_entitlements holds a contract row with no package', 1;
GO

-- =====================================================================
-- Batch 3: host registration names its package
-- =====================================================================
UPDATE [etg].[db_operations] SET [pub_query_mssql] = N'INSERT INTO [dbo].[service_hosts] ([key_guid], [ref_package_guid], [ref_status_enum_guid], [pub_host_name], [pub_pid], [pub_kernel_version], [ref_entrypoint_guid]) SELECT ?, [spm].[key_guid], ?, ?, ?, ?, ? FROM [dbo].[service_packages_manifest] AS [spm] WHERE [spm].[pub_name] = N''unpackaged''', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '1975DA02-7CE6-52CC-BA1B-DCFA1744C586';
GO

-- =====================================================================
-- Batch 4: every ref_package_guid is required
-- =====================================================================
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '41BCA040-2C2C-50BA-8950-5561DCC3DECD';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'ACD165D9-98A6-58A0-A806-8697781E8F91';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '84C145CE-6CAA-5F3C-AD03-8B2AECCCB378';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8A5D1C8B-0D47-5162-9945-39C07A315CCA';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B65ABBBD-331C-58E0-854C-B516D8C549DD';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8ECDAFAF-1603-5E80-9C1D-99912E8697EB';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '1DB6A598-5B51-59E5-AFC8-5AFBC437FDC7';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'D57DD3C7-E8DA-51F1-B99B-D918C8A534EE';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '83BA59A7-77F0-5EF1-B58F-228DC71AE680';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '077A5B5F-CC3B-5BC5-B2DA-ABC6ED8C653F';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4238F088-8E20-56F7-8AEF-23FF229F5465';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F850F3B7-B808-55DF-9248-BE03F9AC8532';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'BE453AD4-924A-56AB-AE76-11691BB6EE59';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '421E66E8-FFF9-52E6-9201-79541B98A2CB';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'CC1FE9F3-3515-592B-A5AD-FED53E5B69C4';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C844EA4A-8660-5669-936E-BCBAABA559CC';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6073508F-9D10-5821-9E8B-B20C1B2FC95E';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '0BA92A8C-BD77-5BFE-969D-70B61DE3569B';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'BAA25F2D-D4D7-539B-B70F-169270320655';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '519F678A-B7FE-50E0-BBDC-C1743BE1AF59';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '9E962D33-B05A-58DA-A533-86F6A8346D9B';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '849EC9D0-6EDB-5769-8C16-DECFD62AF032';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '58B39959-ADF5-597B-8F33-734F40B855D1';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'ABCF420C-8B06-5700-987A-E1DD463C66B0';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'BE706B63-D892-5CD4-A6C8-EFA3CAF68BA3';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'E660C453-8FBD-5596-9F5B-8E067906D182';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '5960DAB8-0B92-5A2C-941A-320D32D32290';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '693262DF-DD9F-5F60-9C91-40422D3477D5';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8BC878CA-A569-5B12-A2CF-C63CF83E8A4C';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2D2A5347-B19C-58D6-BBCD-5B5F9667EE23';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F88008DE-1B68-5CA6-B584-65FA165D335A';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '435BCDFC-1D09-5A52-B0D7-B8FE949E1234';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C1C4D737-DB3F-5A97-9C88-16C81E874F76';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'A78FA054-6443-5035-A8DC-DF074BC5FB09';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '777D1C72-473B-5E97-9D09-46E065DFC8D5';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7056FC64-790D-5ED2-AEAF-8A29EA921ECF';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C3B4EDF4-13EA-5E59-9A76-AA9267E5E455';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8037E512-F645-5E17-9509-79B6B1BA4B24';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F24A3B61-4FB6-5D69-A364-E7A1398AA7CB';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '60E70098-AEAB-5D08-8CFB-84ECC5FC6CD5';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B6C84A13-6163-56C0-9FE4-199D374BD122';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '533CC8E4-B0F3-56FF-AFB7-3DE2E9662124';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '9F58508F-A58B-5884-A02A-B886DD46A965';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'E525D6C2-0AAB-5275-BD91-0E17D66E6571';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'E51D221F-8D0F-555E-8D89-DDD4A77A90D3';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '08501B90-954A-5835-AEFA-2E78291A9341';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4FA7BBF6-7A0C-5C89-846D-453024BF721C';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C3C13E90-509B-5E5D-88C5-683C9F78CFF2';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'AE9E52DC-46A2-590C-B460-D87820C9099F';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '557D3027-9437-549A-A9A2-D0BBC91E07F4';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '4C9932B4-A3D2-5FB7-8189-363FF8E5453B';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6F5F08FD-72A4-543F-AF69-AFD64F7D6A04';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'E6DD52DB-0E30-574E-AB39-E0A20DBD33D1';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6778DC0D-980C-5535-8D11-1162734A668A';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'AE8C7AC5-0FCB-5931-BD9B-559E66BE59A9';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'EE4F6833-2A3F-5488-917B-48145DE75DA1';
UPDATE [etg].[db_columns] SET [pub_is_nullable] = 0, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'F96D1DFD-687D-5D8F-946A-23F45D0ADCD1';
GO

-- =====================================================================
-- Batch 5: the ref_ columns added at the tail stand with the others
-- =====================================================================
UPDATE [etg].[db_columns] SET [pub_ordinal] = -3, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '836779CC-AFFC-5EF5-962D-8E8D8566776A';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '92E04311-6CE5-51A2-8E48-DA4AFB4A4D7F';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '13A2C59D-A86F-50A5-9637-C5B82267F728';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '03B33A64-698D-51D7-A869-2A3DF9803CE5';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6F6C57F9-BE41-5B5C-B41C-DC5E04E07496';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '857BF37C-A111-5216-B4EB-18C8732F00C8';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '42EDD59A-E06B-5561-ADD1-C229ED8F1997';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6D8BBFEF-0F38-5774-9049-90221817C971';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B2172D4C-FF22-5E10-BA3C-9F1A82A6DD80';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '5D9A1E2E-9C7D-53B3-8540-D6CE20FA3614';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'A2D759E3-87CD-5F02-9645-D82265205FEA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '89942025-A77B-58C6-9A61-8028E4AC25BF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2E30F625-643D-5141-A678-EE286CE0E586';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '56AD83C3-F8FE-5AA5-ABF8-D0AA4B326C46';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8D0078D1-6832-5540-83D9-5A3787934199';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'DC129E0B-5465-59F2-864E-CC08724815C1';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C695354D-F59F-5843-BC5C-F92E6F4516B2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2613E060-68BF-5A9C-B3F2-872DAA7FC956';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '09511FD7-2A7F-5F50-A5AB-2E8AADDC246E';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '562D0490-ADE8-5590-84F5-4C9EDCAC2E99';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '387913B3-F8DE-5BF0-B12A-550497C90672';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '297E31A3-6E22-5EC2-8870-5DDD0CABFA50';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6816FE0E-5703-5743-B423-E906421066A8';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '210725E1-407C-58CA-9E13-725DF87BA47E';
UPDATE [etg].[db_columns] SET [pub_ordinal] = -12, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '86AB1496-256E-5818-BFCF-3952B447EF41';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 3, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '836779CC-AFFC-5EF5-962D-8E8D8566776A';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '92E04311-6CE5-51A2-8E48-DA4AFB4A4D7F';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '13A2C59D-A86F-50A5-9637-C5B82267F728';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '03B33A64-698D-51D7-A869-2A3DF9803CE5';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6F6C57F9-BE41-5B5C-B41C-DC5E04E07496';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '857BF37C-A111-5216-B4EB-18C8732F00C8';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '42EDD59A-E06B-5561-ADD1-C229ED8F1997';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6D8BBFEF-0F38-5774-9049-90221817C971';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'B2172D4C-FF22-5E10-BA3C-9F1A82A6DD80';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '5D9A1E2E-9C7D-53B3-8540-D6CE20FA3614';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 8, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'A2D759E3-87CD-5F02-9645-D82265205FEA';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '89942025-A77B-58C6-9A61-8028E4AC25BF';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2E30F625-643D-5141-A678-EE286CE0E586';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '56AD83C3-F8FE-5AA5-ABF8-D0AA4B326C46';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 4, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '8D0078D1-6832-5540-83D9-5A3787934199';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'DC129E0B-5465-59F2-864E-CC08724815C1';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = 'C695354D-F59F-5843-BC5C-F92E6F4516B2';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '2613E060-68BF-5A9C-B3F2-872DAA7FC956';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 5, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '09511FD7-2A7F-5F50-A5AB-2E8AADDC246E';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 6, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '562D0490-ADE8-5590-84F5-4C9EDCAC2E99';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 7, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '387913B3-F8DE-5BF0-B12A-550497C90672';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 9, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '297E31A3-6E22-5EC2-8870-5DDD0CABFA50';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 10, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '6816FE0E-5703-5743-B423-E906421066A8';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 11, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '210725E1-407C-58CA-9E13-725DF87BA47E';
UPDATE [etg].[db_columns] SET [pub_ordinal] = 12, [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '86AB1496-256E-5818-BFCF-3952B447EF41';
GO

-- =====================================================================
-- Batch 6: the helper that names the unpackaged package, as populate reflects it
-- =====================================================================
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_models] WHERE [key_guid] = '1ACDAD78-DB2B-55EC-B8B7-2FFD74BE9EE2') INSERT INTO [etg].[modules_models] ([key_guid], [ref_package_guid], [pub_name], [pub_notes]) VALUES ('1ACDAD78-DB2B-55EC-B8B7-2FFD74BE9EE2', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', N'namespace_input', NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_models_fields] WHERE [key_guid] = 'A223B3D9-F80D-549C-8FD4-3C620112FAD3') INSERT INTO [etg].[modules_models_fields] ([key_guid], [ref_package_guid], [ref_model_guid], [ref_type_guid], [ref_type_model_guid], [pub_name], [pub_ordinal], [pub_is_nullable], [pub_is_collection], [pub_default_value], [pub_max_length]) VALUES ('A223B3D9-F80D-549C-8FD4-3C620112FAD3', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', '1ACDAD78-DB2B-55EC-B8B7-2FFD74BE9EE2', '1BDC1401-59AB-5FE2-9611-A29BBADB5DFF', NULL, N'namespace', 1, 0, 0, NULL, NULL);
IF NOT EXISTS (SELECT 1 FROM [etg].[modules_functions] WHERE [key_guid] = '2C1E9E0D-2345-5AE3-8EAB-76398FF39666') INSERT INTO [etg].[modules_functions] ([key_guid], [ref_package_guid], [ref_module_guid], [ref_input_model_guid], [ref_output_model_guid], [pub_name], [pub_is_async], [pub_notes]) VALUES ('2C1E9E0D-2345-5AE3-8EAB-76398FF39666', '7E203E54-5538-5C0F-B6E5-D276DCD04C36', '755AD14A-3E55-5DAC-B629-7AF0A1AD7223', '1ACDAD78-DB2B-55EC-B8B7-2FFD74BE9EE2', '3203D250-CA5C-5B09-836C-6B6E89B72032', N'unpackaged_key', 0, NULL);
GO

-- =====================================================================
-- Batch 7: guards and the version
-- =====================================================================
DECLARE @failed NVARCHAR(400) = NULL;
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [dbo].[service_packages_manifest] WHERE [key_guid] IN ('9CF75220-E0BA-5A46-881B-C40408EFC312')) = 1) SET @failed = N'guard 1: the 1 service_packages_manifest rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models] WHERE [key_guid] IN ('1ACDAD78-DB2B-55EC-B8B7-2FFD74BE9EE2')) = 1) SET @failed = N'guard 2: the 1 modules_models rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_models_fields] WHERE [key_guid] IN ('A223B3D9-F80D-549C-8FD4-3C620112FAD3')) = 1) SET @failed = N'guard 3: the 1 modules_models_fields rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[modules_functions] WHERE [key_guid] IN ('2C1E9E0D-2345-5AE3-8EAB-76398FF39666')) = 1) SET @failed = N'guard 4: the 1 modules_functions rows exist';
IF @failed IS NULL AND NOT ((SELECT COUNT(*) FROM [etg].[db_operations] WHERE [key_guid] = '1975DA02-7CE6-52CC-BA1B-DCFA1744C586' AND CHARINDEX(N'unpackaged', [pub_query_mssql]) > 0) = 1) SET @failed = N'guard 5: db:service:hosts:host_register:1 holds its new text';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [pub_name] = N'ref_package_guid' AND [pub_is_nullable] = 1)) SET @failed = N'guard 6: no ref_package_guid is declared nullable';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '02969BDC-99E3-58B1-8DD3-33053E273D41' AND [pub_ordinal] BETWEEN 1 AND 13) = 13) SET @failed = N'guard 7: the columns of dbo.system_accounts_clients are numbered 1 to 13';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '0F32796B-79CC-541C-AB00-A81B429D5A0F' AND [pub_ordinal] BETWEEN 1 AND 13) = 13) SET @failed = N'guard 8: the columns of dbo.system_accounts_sessions are numbered 1 to 13';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '86D09D20-B6AB-5758-8AAB-05D23D6457F3' AND [pub_ordinal] BETWEEN 1 AND 9) = 9) SET @failed = N'guard 9: the columns of dbo.system_accounts_users are numbered 1 to 9';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '92259CBD-5FF5-5F5D-AEE4-0CE2252FAD10' AND [pub_ordinal] BETWEEN 1 AND 10) = 10) SET @failed = N'guard 10: the columns of dbo.system_organizations_members are numbered 1 to 10';
IF @failed IS NULL AND NOT ((SELECT COUNT(DISTINCT [pub_ordinal]) FROM [etg].[db_columns] WHERE [ref_table_guid] = '190973DA-3E3F-58FD-ACA1-546FEFF60401' AND [pub_ordinal] BETWEEN 1 AND 14) = 14) SET @failed = N'guard 11: the columns of dbo.system_security_contexts are numbered 1 to 14';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [dbo].[service_packages_manifest] WHERE [key_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312' AND ([ref_package_guid] <> [key_guid] OR [pub_is_sealed] <> 1))) SET @failed = N'guard 12: unpackaged owns its own row and is sealed';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [etg].[components] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[components_dependencies] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_columns] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_constraints] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_constraints_columns] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_indexes] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_indexes_columns] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_operations] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_operations_models] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_operations_models_fields] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_procedures] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[db_tables] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[entrypoints] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[modules] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[modules_dependencies] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[modules_functions] WHERE [ref_package_guid] IS NULL)) SET @failed = N'guard 13: no contract row is without a package (1 of 2)';
IF @failed IS NULL AND NOT (NOT EXISTS (SELECT 1 FROM [etg].[modules_models] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[modules_models_fields] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_enums_types] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_libraries] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_libraries_functions] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_libraries_hashes] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_libraries_models] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_libraries_models_fields] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[primitives_types] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_domains] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_domains_roles] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_functions] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_namespaces] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_subdomains] WHERE [ref_package_guid] IS NULL) AND NOT EXISTS (SELECT 1 FROM [etg].[urn_subdomains_entitlements] WHERE [ref_package_guid] IS NULL)) SET @failed = N'guard 14: no contract row is without a package (2 of 2)';
IF @failed IS NULL
BEGIN
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.9', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '7E203E54-5538-5C0F-B6E5-D276DCD04C36';
  UPDATE [dbo].[service_packages_manifest] SET [pub_version] = '0.3.9', [priv_modified_on] = SYSDATETIMEOFFSET() WHERE [key_guid] = '9CF75220-E0BA-5A46-881B-C40408EFC312';
END
ELSE
BEGIN
  DECLARE @msg NVARCHAR(500) = N'v0.3.9: kernel keeps its version; ' + @failed;
  THROW 50000, @msg, 1;
END
GO
